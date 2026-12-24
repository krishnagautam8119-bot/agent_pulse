import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend.agentpulse.main import app
from backend.agentpulse.providers import PROVIDERS
from backend.agentpulse.store import db


class ProviderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = {p[1]: "secret-"+slug for slug, p in PROVIDERS.items()}
        self.enterContext(patch.dict(os.environ, AGENTPULSE_STANDALONE="1", SUPABASE_URL="", AGENTPULSE_DB=folder.name+"/test.db", **env))
        self.client = self.enterContext(TestClient(app))

    def test_requests_and_usage(self):
        for slug, (_, key, endpoint, _) in PROVIDERS.items():
            with self.subTest(provider=slug):
                text = {"type": "text", "text": "OK"}
                usage = {"input_tokens": 12, "output_tokens": 4}
                if slug == "gemini":
                    reply = {"steps": [{"type": "model_output", "content": [text]}],
                             "usage": {"total_input_tokens": 12, "total_output_tokens": 4}}
                elif slug == "claude":
                    reply = {"content": [text], "usage": usage}
                else:
                    reply = {"output": [{"type": "message", "content": [{"type": "output_text","text": "OK"}]}],
                             "usage": usage}
                with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(200, json=reply)) as send:
                    res = self.client.post(f"/api/{slug}/launch", json={"task": "hello"})
                    self.assertEqual(res.status_code, 200, res.text)
                    args, kwargs = send.call_args
                    self.assertEqual(args[0], endpoint)
                    auth = {"gemini":"x-goog-api-key", "claude":"x-api-key"}.get(slug,"Authorization")
                    self.assertEqual(kwargs["headers"][auth], ("Bearer " if auth=="Authorization" else "")+os.environ[key])
                    self.assertNotIn("secret-", str(kwargs["json"]))
                    self.assertIn("hello", str(kwargs["json"]))
                    result = res.json()
                    self.assertEqual((result["answer"],result["inputs"],result["outputs"]), ("OK",12,4))
                    with db() as conn:
                        row = conn.execute("SELECT status,agent_id,input_tokens,output_tokens FROM executions WHERE trace_id=?", (result["trace"],)).fetchone()
                        self.assertEqual(tuple(row), ("success",slug,12,4))

    def test_redaction(self):
        with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(429,text="secret-grok")):
            res = self.client.post("/api/grok/launch",json={"task":"hi"})
        self.assertEqual(res.status_code,502)
        self.assertNotIn("secret",res.text)
        with db() as conn:
            error = conn.execute("SELECT error_message FROM executions WHERE agent_id='grok'").fetchone()[0]
            self.assertIn("429",error)
            self.assertNotIn("secret",error)

    def test_missing_key(self):
        for slug, (_,key,_,_) in PROVIDERS.items():
            del os.environ[key]
            self.assertIn(key,self.client.get(f"/api/{slug}/health").json()["status"])
            self.assertEqual(self.client.post(f"/api/{slug}/launch",json={"task":"hi"}).status_code,503)

    def test_timeout_and_offline(self):
        for slug in PROVIDERS:
            for exc,detail in [(httpx.ReadTimeout('internal'), 'timed out'),
                               (httpx.ConnectError('internal'), 'Could not reach')]:
                with patch.object(httpx.AsyncClient,'post',side_effect=exc):
                    res=self.client.post('/api/'+slug+'/launch',json={'task':'test'})
                self.assertEqual(res.status_code,502)
                self.assertIn(detail,res.json()['detail'])
                self.assertNotIn('internal',res.text)
            self.assertFalse(self.client.get('/api/'+slug+'/health').json()['busy'])
