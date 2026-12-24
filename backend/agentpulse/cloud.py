"""Single-worker workspace context. Child tasks inherit the verified scope."""
import base64
import json
import os
import re
import time
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from uuid import UUID

import httpx
from fastapi import HTTPException
from psycopg import OperationalError, InterfaceError
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

current = ContextVar("workspace", default=None)


def standalone():
    return (os.getenv("AGENTPULSE_STANDALONE") == "1" and
            not os.getenv("RENDER") and os.getenv("AGENTPULSE_HOSTED") != "1"
            and not os.getenv("SUPABASE_URL"))


async def verify(token):
    if not token or len(token) > 16384 or not token.isascii() or not token.isprintable():
        raise HTTPException(401, "Sign in to continue.")
    try:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
            result = await client.get(os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/user",
                                      headers={"apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"],
                                               "Authorization": "Bearer " + token})
        if result.status_code in (401, 403, 400):
            raise HTTPException(401, "Session expired. Sign in again.")
        result.raise_for_status()
        user = result.json()
        # Only inspect claims after Supabase has authenticated this exact JWT.
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if (user.get("is_anonymous") or not user.get("email_confirmed_at")
                or claims["sub"] != user["id"] or claims["role"] != "authenticated"
                or int(claims["exp"]) <= time.time()):
            raise HTTPException(401, "Verify your email or sign in again.")
        name = (user.get("user_metadata") or {}).get("full_name")
        return str(UUID(user["id"])), int(claims["exp"]), name[:100] if isinstance(name, str) else ""
    except (KeyError, TypeError, IndexError, ValueError, httpx.HTTPError):
        raise HTTPException(503, "Authentication unavailable.") from None


class Row(dict):
    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def row_factory(cursor):
    make = dict_row(cursor)
    def convert(values):
        row = make(values)
        row.pop("owner", None)
        row.pop("rowid", None)
        return Row(row)
    return convert


@lru_cache(maxsize=1)
def pool():
    dsn = os.getenv("AGENTPULSE_DATABASE_URL")
    if not dsn:
        raise HTTPException(503, "Workspace storage is not configured.")
    return ConnectionPool(dsn, min_size=0, max_size=4, open=True,
                          timeout=8, kwargs=dict(prepare_threshold=None, row_factory=row_factory))


class Postgres:
    """Adapt the existing parameterized SQLite statements to PostgreSQL."""
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql, args=()):
        sql = sql.replace("?", "%s")
        if "INSERT OR IGNORE" in sql:
            sql = sql.replace("INSERT OR IGNORE", "INSERT") + " ON CONFLICT DO NOTHING"
        sql = sql.replace("ON CONFLICT(trace_id", "ON CONFLICT(owner,trace_id")
        sql = sql.replace("min(executions.start_at", "least(executions.start_at")
        sql = re.sub(r"json_extract\(([\w.]+),'\$\.([\w.]+)'\)",
                     lambda m: "(" + m[1] + "::jsonb #>> '{" + m[2].replace(".", ",") + "}')", sql)
        sql = sql.replace("ELSE 0 END AS incomplete", "ELSE false END AS incomplete")
        sql = sql.replace("group_concat(e.agent_id || '=' || e.status)",
                          "string_agg(e.agent_id || '=' || e.status, ',' order by e.start_at)")
        sql = sql.replace("GROUP BY w.id ORDER", "GROUP BY w.owner,w.id,l.owner,l.trace_id ORDER")
        sql = sql.replace("SELECT %s UNION SELECT retry_of", "SELECT %s::text UNION SELECT retry_of")
        return self.conn.execute(sql, args)


@contextmanager
def database(uid):
    try:
        with pool().connection() as conn:
            # Both settings are transaction-scoped and require one round trip.
            identity = conn.execute("""select current_user,
                set_config('search_path', 'agentpulse, pg_catalog', true),
                set_config('agentpulse.uid', %s, true)""", (uid,)).fetchone()
            if identity[0] != "agentpulse_api":
                raise HTTPException(503, "Use the restricted database role.")
            yield Postgres(conn)
    except (OperationalError, InterfaceError):
        raise HTTPException(503, "Workspace storage unavailable. Try again shortly.") from None


def authorize(provider, charge=True):
    if standalone():
        return
    space = current.get()
    allowed = os.getenv("AGENTPULSE_ALLOWED_USERS", "").split(",")
    enabled = os.getenv("AGENTPULSE_PROVIDERS", "ollama,codex,gemini,claude,grok,perplexity")
    if provider not in enabled.split(","):
        raise HTTPException(403, "Provider disabled by the owner.")
    if not space.uid or space.uid not in [v.strip() for v in allowed]:
        raise HTTPException(403, "Provider access requires owner approval.")
    if not charge:
        return
    now = time.monotonic()
    space.calls = [stamp for stamp in space.calls if now - stamp < 60]
    if len(space.calls) >= 4:
        raise HTTPException(429, "Wait a minute before running another task.")
    space.calls.append(now)
    with database(space.uid) as conn:
        limit = max(0, int(os.getenv("AGENTPULSE_DAILY_LIMIT", "20")))
        if not limit or not conn.execute("""
            insert into usage(calls) values(1) on conflict(owner,day)
            do update set calls=usage.calls+1 where usage.calls < ? returning calls
        """, (limit,)).fetchone():
            raise HTTPException(429, "Daily execution limit reached.")
