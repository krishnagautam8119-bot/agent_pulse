import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.agentpulse.main import app
from backend.agentpulse.store import db


class CodexTests(unittest.TestCase):
    def test_codex(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "AGENTPULSE_STANDALONE": "1", "SUPABASE_URL":"", "AGENTPULSE_DB": folder + "/db", "AGENTPULSE_CODEX": "0",
            "PATH": folder + os.pathsep + os.environ["PATH"], "CODEX_API_KEY": "dummy"
        }), TestClient(app) as client:
            url = "/api/codex/launch"
            self.assertEqual(client.post(url, json={"task":"hi"}).status_code, 503)
            cli = Path(folder) / "codex"
            cli.write_text("""#!/bin/sh
read -r task || true
[ "$task" = "hi" ] || exit 1
echo '{"type":"item.completed","item":{"type":"agent_message","text":"hello"}}'
echo '{"type":"turn.completed","usage":{"input_tokens":4,"output_tokens":2}}'
""")
            cli.chmod(0o700)
            os.environ["AGENTPULSE_CODEX"] = "1"
            self.assertEqual(client.post(url, json={"task":" "}).status_code, 422)
            result = client.post(url, json={"task":"hi"}).json()
            self.assertEqual(result["answer"], "hello")
            self.assertEqual(client.post(url, json={"task":"fail"}).status_code, 502)
            with db() as conn:
                rows = conn.execute("SELECT status,input_tokens,output_tokens FROM executions WHERE agent_id='openai-codex' ORDER BY status")
                self.assertEqual(list(map(tuple,rows)),[("failed",0,0),("success",4,2)])
