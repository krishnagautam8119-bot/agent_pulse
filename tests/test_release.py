"""Synthetic tests for the telemetry contract and client transport."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.agentpulse.main import app
from backend.agentpulse.read import summarize
from sdk.client import Client, _NoRedirect
from datetime import datetime, timedelta, timezone


class ReleaseTests(unittest.TestCase):
    def test_sdk_rejects_remote_http(self):
        with self.assertRaises(ValueError):
            Client('http://example.invalid', token='fixture')

    def test_sdk_never_forwards_auth_on_redirect(self):
        self.assertIsNone(_NoRedirect().redirect_request(None,None,302,'',{},'https://other.invalid'))

    def test_wrong_status_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', AGENTPULSE_STANDALONE='1',
                SUPABASE_URL='',AGENTPULSE_DB=tmp+'/test.db'),TestClient(app) as c:
            for kind,status in [('start','failed'),('finish','running')]:
                payload=Client.event(trace_id='one',workflow_id='job',agent_id='agent',span_id='span',
                                     event_type=kind,status=status)
                self.assertEqual(c.post('/api/telemetry',json=payload).status_code,422)
            self.assertEqual(c.get('/api/workflows?environment=external').json(),[])

    def test_latency_independent_of_cost_rank(self):
        stamp=datetime.now(timezone.utc)
        spans=[dict(end_at=stamp.isoformat(),status='success',estimated_cost=i,
                    input_tokens=1,output_tokens=1,duration_ms=3000 if not i else 2,
                    trace_id=str(i),workflow_id=str(i),agent_id='a') for i in range(7)]
        result=summarize(spans,[],[],[],[],stamp-timedelta(hours=1),stamp)
        self.assertEqual(result['slowest_trace'],'0')
        self.assertEqual(result['expensive'][0]['trace_id'],'6')

    def test_blank_task_never_reserves_quota(self):
        import asyncio
        from fastapi import HTTPException
        from backend.agentpulse.main import local_launch, LocalLaunch
        with patch('backend.agentpulse.main.authorize') as check:
            with self.assertRaises(HTTPException) as result:
                asyncio.run(local_launch(LocalLaunch(task='    ')))
            self.assertEqual(result.exception.status_code,422)
            check.assert_not_called()

    def test_profile_validation(self):
        from pydantic import ValidationError
        from backend.agentpulse.main import Preferences
        with self.assertRaises(ValidationError):
            Preferences(full_name='  ')
        self.assertEqual(Preferences(full_name='Alex').full_name,'Alex')

    def test_previous_partial_usage(self):
        import sqlite3
        from backend.agentpulse.store import SCHEMA
        from backend.agentpulse.read import dataset
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.executescript(SCHEMA)
        stamp=(datetime.now(timezone.utc)-timedelta(minutes=90)).isoformat()
        db.execute("""INSERT INTO executions(trace_id,span_id,status,environment,start_at,end_at,input_tokens)
                      VALUES ('old','span','success','external',?,?,13)""",(stamp,stamp))
        self.assertEqual(dataset(db,'external',60)['previous']['tokens'],13)
