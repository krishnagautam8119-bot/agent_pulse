"""Single-user loopback only. Set AGENTPULSE_CODEX=chatgpt for local login or 1 for API."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .providers import ProviderError


def command():
    if os.name == "nt":
        # Avoid invoking npm's .cmd wrapper through a shell.
        shim = shutil.which("codex.cmd")
        if shim:
            script = Path(shim).parent / "node_modules/@openai/codex/bin/codex.js"
            node = shutil.which("node.exe")
            if node and script.is_file():
                return [node, str(script)]
        exe = shutil.which("codex.exe")
    else:
        exe = shutil.which("codex")
    return [exe] if exe else []


def configuration():
    mode = os.getenv("AGENTPULSE_CODEX")
    if mode not in ("1", "chatgpt"):
        return "Set AGENTPULSE_CODEX=chatgpt for local login or 1 for API, then restart."
    if not command():
        return "Install Codex CLI and Node.js on the backend."
    if mode == "1" and not os.getenv("CODEX_API_KEY"):
        return "Set CODEX_API_KEY or choose chatgpt mode and restart."
    return "Configured"


def environment(folder):
    allowed = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
               "LANG", "LC_ALL", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA")
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    if os.getenv("AGENTPULSE_CODEX") == "chatgpt":
        for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "CODEX_HOME",
                  "HOMEDRIVE", "HOMEPATH", "USERNAME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR",
                  "DBUS_SESSION_BUS_ADDRESS"):
            if k in os.environ:
                env[k] = os.environ[k]
    elif os.getenv("AGENTPULSE_CODEX") == "1":
        env.update(HOME=folder, USERPROFILE=folder, CODEX_HOME=folder,
                   CODEX_API_KEY=os.environ["CODEX_API_KEY"])
    else:
        raise ProviderError("Codex is disabled.")
    return env


def run(task):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        cmd = command()
        if not cmd:
            raise ProviderError("Codex executable missing.")
        args = cmd + ["exec", "--json", "--ephemeral", "--ignore-user-config",
                      "--skip-git-repo-check", "--sandbox", "read-only",
                      "--disable", "shell_tool", "-c", 'web_search="disabled"', "-"]
        try:
            result = subprocess.run(args, cwd=folder, env=environment(folder),
                                    input=task.encode(), capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            raise ProviderError("Timed out after 90 seconds.") from None
    answer = usage = None
    errors = [result.stderr.decode(errors="replace")]
    for line in result.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "item.completed" and event["item"]["type"] == "agent_message":
            answer = event["item"]["text"]
        elif kind == "turn.completed":
            usage = event.get("usage")
        elif kind in ("error", "turn.failed"):
            errors.append(str(event))
    if result.returncode or not answer or not usage:
        detail = " ".join(errors).lower()
        if "quota" in detail or "usage limit" in detail:
            raise ProviderError("Usage limit reached. Check the selected account.")
        if any(s in detail for s in ("login", "sign in", "unauthorized", "401")):
            raise ProviderError("Check Codex login status and authentication mode.")
        if "unexpected argument" in detail or "unknown feature" in detail:
            raise ProviderError("CLI option unsupported. Check Codex CLI version.")
        raise ProviderError("No completed response. Check Codex CLI in the same terminal.")
    return answer, usage["input_tokens"], usage["output_tokens"]


async def execute(task):
    return await asyncio.to_thread(run, task)
