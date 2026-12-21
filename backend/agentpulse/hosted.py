"""Single-worker hosted access gate. Restarting clears grants and fails closed."""
import base64
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import secrets
import time
from urllib.parse import parse_qs

from starlette.requests import HTTPConnection, Request
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse

COOKIE = "__Host-agentpulse"
TTL = 86400


@dataclass
class Grant:
    name: str
    code: str
    expires: float
    status: str = "pending"


def page(title, content, status=200):
    return HTMLResponse(f"""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>{title} · AgentPulse</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f6fb;color:#181c37;font:16px/1.5 system-ui}}
main{{width:min(94%,620px);margin:9vh auto;background:white;padding:clamp(22px,5vw,46px);border:1px solid #dddfea;border-radius:20px}}
header{{font-weight:750;color:#5045c8}}h1{{letter-spacing:-.04em;line-height:1.15}}
p,small{{color:#555d73}}input,button{{font:inherit;border-radius:9px;padding:11px 15px}}
input{{width:100%;border:1px solid #aab0c8;margin:8px 0 16px}}
button{{background:#5146d2;color:white;border:0;font-weight:600;cursor:pointer;margin:5px 6px 5px 0}}
button.alt{{background:#eef0fb;color:#343859}}a{{color:#433abf}}article,footer{{border-top:1px solid #dddfea;padding-top:18px;margin-top:24px;overflow-wrap:anywhere}}
code{{display:inline-block;font-size:18px;background:#eff0fc;padding:6px;border-radius:6px}}
</style><main><header>◈ AgentPulse</header><h1>{title}</h1>{content}</main></html>""",
        status_code=status, headers={"Cache-Control":"no-store","Content-Security-Policy":
        "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"})


class Hosted:
    def __init__(self, app, password, host):
        self.app = app
        self.host = host
        if len(password) < 16 or not host:
            raise RuntimeError("Set RENDER_EXTERNAL_HOSTNAME and AGENTPULSE_PASSWORD (16+ characters)")
        self.auth = b"Basic " + base64.b64encode(("admin:" + password).encode())
        self.grants = {}

    def admin_page(self):
        rows = []
        for item in reversed(list(self.grants.values())):
            actions = (("approve","Approve"),("deny","Deny")) if item.status == "pending" else (("revoke","Revoke"),)
            buttons = "".join(f'<button name=action value="{a}" class="{"alt" if a!="approve" else ""}">{label}</button>' for a,label in actions)
            rows.append(f'<article><strong>{escape(item.name)}</strong> · {item.status}<p><code>{item.code}</code></p>'
                        f'<form method=post action="/access/admin"><input type=hidden name=code value="{item.code}">{buttons}</form></article>')
        return page("Access requests", "<p>Names are unverified. Confirm the code with someone you know before approving. Viewers can read all shared traces for up to 24 hours.</p>"
                    + ("".join(rows) or "<p>No active requests.</p>") +
                    '<footer><a href="/access/admin">Refresh</a> · <a href="/">Open dashboard</a></footer>')

    def visitor_page(self, grant):
        if grant:
            return page("Waiting for approval", f"<p>Send this request code to the owner through a trusted channel.</p><code>{grant.code}</code>"
                        '<p>Return in this browser once approved.</p><a href="/">Check access</a>')
        return page("Request access", """<p>Ask the owner for permission to view the AgentPulse dashboard and shared traces.</p>
<form method=post action="/access/request"><label>Your name<input name=name autocomplete=name maxlength=70 required></label>
<button>Request access</button></form><p>Approval applies to this browser only.</p>
<footer><a href="/owner">Owner sign-in</a></footer>""")

    async def __call__(self, scope, receive, send):
        kind = scope["type"]
        if kind not in ("http","websocket"):
            return await self.app(scope,receive,send)
        conn = HTTPConnection(scope)
        path = scope["path"]
        method = scope.get("method")
        headers = conn.headers
        admin = secrets.compare_digest(headers.get("authorization","").encode("latin1"), self.auth)
        same = headers.get("origin") == "https://" + self.host
        for key,item in list(self.grants.items()):
            if item.expires <= time.monotonic():
                del self.grants[key]
        token = sha256(conn.cookies.get(COOKIE,"").encode()).digest()
        grant = self.grants.get(token)
        def allowed():
            return admin or (grant and grant.status=="approved" and self.grants.get(token) is grant
                             and grant.expires > time.monotonic())
        if kind == "websocket":
            if not same or not allowed():
                return await send({"type":"websocket.close","code":1008})
            closed = False
            async def guarded(message):
                nonlocal closed
                if closed:
                    return
                if not allowed():
                    closed = True
                    return await send({"type":"websocket.close","code":1008})
                await send(message)
            return await self.app(scope,receive,guarded)
        if method == "GET" and path == "/api/health":
            return await self.app(scope,receive,send)
        def reply(response):
            return response(scope,receive,send)
        if method not in ("GET","HEAD") and not same:
            return await reply(PlainTextResponse("Invalid origin",403))
        if path in ("/access/admin","/owner") and not admin:
            return await reply(PlainTextResponse("Owner sign-in required",401,headers={
                "WWW-Authenticate":'Basic realm="AgentPulse"', "Cache-Control":"no-store"}))
        if method == "POST" and path in ("/access/request","/access/admin"):
            body = bytearray()
            async for chunk in Request(scope,receive).stream():
                body.extend(chunk)
                if len(body)>2048:
                    return await reply(PlainTextResponse("Form too large",413))
            data = parse_qs(body.decode(errors="replace"))
            if path == "/access/admin":
                code = data.get("code",[""])[0]
                action = data.get("action",[""])[0]
                for key,item in list(self.grants.items()):
                    if item.code == code:
                        if action == "approve" and item.status == "pending":
                            item.status = "approved"
                            item.expires = time.monotonic()+TTL
                        elif action in ("deny","revoke"):
                            del self.grants[key]
                return await reply(RedirectResponse("/access/admin",303))
            if grant or admin:
                return await reply(RedirectResponse("/",303))
            name = data.get("name",[""])[0].strip()
            if not 1 <= len(name) <= 70:
                return await reply(page("Enter a name",'<a href="/">Try again</a>',400))
            if len(self.grants)>=200:
                return await reply(page("Request limit reached","Try again later.",429))
            secret = secrets.token_urlsafe(32)
            self.grants[sha256(secret.encode()).digest()] = Grant(name,secrets.token_hex(8),time.monotonic()+TTL)
            response = RedirectResponse("/",303)
            response.set_cookie(COOKIE,secret,secure=True,httponly=True,samesite="lax",max_age=TTL*2)
            return await reply(response)
        if path in ("/access/admin","/owner"):
            return await reply(self.admin_page())
        if not allowed():
            if path in ("/","/index.html") and method=="GET":
                return await reply(self.visitor_page(grant))
            return await reply(PlainTextResponse("Approval required",401))
        if not admin and method not in ("GET","HEAD"):
            return await reply(PlainTextResponse("Viewer access only",403))
        async def private(message):
            if message["type"]=="http.response.start":
                message["headers"]=[(k,v) for k,v in message["headers"] if k.lower()!=b"cache-control"]+[(b"cache-control",b"private, no-store")]
            await send(message)
        return await self.app(scope,receive,private)
