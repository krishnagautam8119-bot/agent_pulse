"""Managed workflow model routing, authorization and retry without live API calls."""
import json
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.agentpulse import cloud, providers, workflow_models
from backend.agentpulse.local import ORDER
from backend.agentpulse.main import app, local


class WorkflowModelTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.dict(os.environ, {
            "AGENTPULSE_STANDALONE": "1", "SUPABASE_URL": "",
            "AGENTPULSE_DB": folder.name + "/test.sqlite",
            "AGENTPULSE_MANAGED_CLOUD": "1", "GEMINI_API_KEY": "mock-not-a-real-key",
            "ANTHROPIC_API_KEY": "mock-not-a-real-key",
            "GEMINI_MODEL": "gemini-test", "GEMINI_WORKFLOW_MODELS": "gemini-other",
            "CLAUDE_MODEL": "claude-test", "GROK_WORKFLOW_MODELS": "",
            "XAI_API_KEY": "",
        }))
        self.enterContext(patch.object(local.client, "check", return_value=None))
        self.enterContext(patch.object(local.client, "chat", return_value=(
            "Local answer", {"prompt_eval_count": 4, "eval_count": 2, "stop_reason": "stop"})))
        self.calls = []
        async def execute(provider, prompt, model=None):
            self.calls.append((provider, model, prompt))
            return "Cloud answer " + str(len(self.calls)), 5, None
        self.enterContext(patch.object(providers, "execute", side_effect=execute))
        self.plan = workflow_models.default_plan(local.client.model)
        self.plan["research"] = {"provider": "gemini", "model": "gemini-other"}
        self.plan["coding"] = {"provider": "claude", "model": "claude-test"}

    def start(self, client, **options):
        body = {"task": "Verify coordinated execution", "request_id": "unique",
                "agent_models": self.plan, "cloud_acknowledged": True, **options}
        return client.post("/api/local/launch", json=body)

    def await_trace(self, client, trace):
        for _ in range(80):
            result = client.get("/api/traces/" + trace + "?environment=local")
            if result.status_code == 200 and result.json()["workflow"]["status"] != "running":
                return result.json()
            time.sleep(.025)
        self.fail("Managed workflow did not reach terminal state.")

    def test_model_catalog_and_gates(self):
        with TestClient(app) as client:
            data = client.get("/api/local/health").json()
            self.assertIn({"provider": "gemini", "model": "gemini-other"}, data["models"])
            self.assertIn({"provider": "claude", "model": "claude-test"}, data["models"])
            self.assertNotIn("mock-not-a-real-key", json.dumps(data))
            self.assertNotIn("grok", {c["provider"] for c in data["models"]})
            self.assertEqual(self.start(client, cloud_acknowledged=False).status_code, 422)
            self.assertEqual(self.start(client, agent_models={"research": self.plan["research"]}).status_code, 422)
            invalid = {**self.plan, "research": {"provider": "gemini", "model": "unapproved-id"}}
            self.assertEqual(self.start(client, agent_models=invalid).status_code, 422)
            with patch.dict(os.environ, AGENTPULSE_MANAGED_CLOUD="0"):
                self.assertEqual(self.start(client).status_code, 422)
                self.assertEqual({x["provider"] for x in client.get("/api/local/health").json()["models"]}, {"ollama"})
            self.assertEqual(self.calls, [])

    def test_managed_trace_and_retry_preserve_model_choices(self):
        with TestClient(app) as client:
            fault = {"agent": "coding", "kind": "execution"}
            response = self.start(client, failure=fault)
            self.assertEqual(response.status_code, 202, response.text)
            start = response.json()["trace_id"]
            failed = self.await_trace(client, start)
            self.assertEqual(failed["workflow"]["status"], "failed")
            self.assertEqual([s["agent_id"] for s in failed["spans"]], ORDER[:4])
            self.assertEqual([(p,m) for p,m,_ in self.calls], [("gemini","gemini-other"),("claude","claude-test")])
            self.assertIn("Local answer", self.calls[0][2])
            self.assertIn("Cloud answer 1", self.calls[1][2])
            changed = {**self.plan, "research": {"provider": "gemini", "model": "gemini-test"}}
            self.assertEqual(self.start(client, agent_models=changed, failure=fault).status_code,409)
            with patch.dict(os.environ, AGENTPULSE_MANAGED_CLOUD="0"):
                self.assertEqual(client.post("/api/local/retry/" + start).status_code, 422)
            response = client.post("/api/local/retry/" + start)
            self.assertEqual(response.status_code, 202, response.text)
            retried = self.await_trace(client, response.json()["trace_id"])
            self.assertEqual(retried["workflow"]["status"], "success")
            self.assertEqual([s["agent_id"] for s in retried["spans"]], ORDER[3:])
            self.assertEqual(retried["spans"][0]["inference"]["provider"], "claude")
            self.assertEqual(retried["spans"][0]["inference"]["model"], "claude-test")
            self.assertIsNone(retried["spans"][0]["output_tokens"])
            self.assertEqual(len(self.calls), 3)
            self.assertEqual([c[0] for c in self.calls], ["gemini","claude","claude"])
            self.assertGreater(client.get("/api/dashboard?environment=local").json()["inference"]["cloud_unpriced"], 0)

    def test_single_approved_model_for_all_agents(self):
        self.plan = {role: {"provider": "gemini", "model": "gemini-test"} for role in ORDER}
        with TestClient(app) as client:
            response = self.start(client)
            self.assertEqual(response.status_code,202,response.text)
            done = self.await_trace(client,response.json()["trace_id"])
            self.assertEqual(done["workflow"]["status"], "success")
            self.assertEqual(len(self.calls), 6)
            self.assertTrue(all(c[:2] == ("gemini","gemini-test") for c in self.calls))
            self.assertTrue(all(s["inference"]["model"]=="gemini-test" for s in done["spans"]))

    def test_server_provider_access_is_enforced(self):
        def permission(provider, charge=False):
            if provider == "claude":
                raise HTTPException(403,"Provider disabled by owner")
        with patch.object(cloud,"authorize",side_effect=permission):
            with self.assertRaises(HTTPException) as denied:
                workflow_models.validate_plan(self.plan,local.client.model,cloud_acknowledged=True)
            self.assertEqual(denied.exception.status_code,403)

    def test_model_id_is_forwarded_to_fixed_provider_endpoint(self):
        url, headers, body = providers.request_data("gemini","Task",model="gemini-other")
        self.assertEqual(url,providers.PROVIDERS["gemini"][2])
        self.assertEqual(body["model"],"gemini-other")
        self.assertNotIn("mock-not-a-real-key",json.dumps(body))
