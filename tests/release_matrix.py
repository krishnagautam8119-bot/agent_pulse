"""Local browser checks against a dedicated loopback server with no external credentials."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn

if not __debug__:
    raise SystemExit("Assertions required")
output = Path(".runtime/review")
output.mkdir(exist_ok=True, parents=True)
env = {
    k: os.environ[k]
    for k in ("HOME", "PATH", "LANG", "PLAYWRIGHT_BROWSERS_PATH", "TMPDIR")
    if k in os.environ
}
with tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
    for name in ("MOZ_APP_DATA", "MOZ_LOCAL_APP_DATA"):
        folder = Path(temp) / name
        folder.mkdir()
        env[name] = str(folder)
    os.environ.clear()
    os.environ.update(
        env, AGENTPULSE_DB=str(Path(temp) / "review.db"), AGENTPULSE_CODEX="0"
    )
    sock.bind(("127.0.0.1", 0))
    env["QA_PORT"] = str(sock.getsockname()[1])
    server = uvicorn.Server(
        uvicorn.Config(
            "backend.agentpulse.main:app", log_level="error", access_log=False
        )
    )
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    try:
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        for module in ["browser_matrix", "layout_matrix"]:
            subprocess.run(
                [sys.executable, "-m", "tests." + module],
                check=True,
                env=env,
                timeout=600,
            )
    finally:
        server.should_exit = True
        thread.join(timeout=10)
