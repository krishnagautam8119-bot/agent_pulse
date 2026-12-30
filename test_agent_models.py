import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from backend.agentpulse.local import Local
from backend.agentpulse.store import initialize, db


class Fake:
    model = 'base'

    def __init__(self):
        self.calls = []

    async def check(self):
        self.calls.append('check:' + self.model)

    async def chat(self, system, payload, stream):
        self.calls.append(self.model)
        return 'Valid complete step.', {}


class Routing(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, AGENTPULSE_DB=tmp.name+'/qa.db',
                         AGENTPULSE_LOCAL_MODELS='coder, base, cloud-test')
        env.start()
        self.addCleanup(env.stop)
        initialize()
        self.runner = Local(AsyncMock())
        self.runner.client = Fake()

    async def test_recovery(self):
        r = self.runner
        first = await r.launch('test', models={'coding':'coder'},
                               failure={'agent':'coding','kind':'timeout'})
        await r.task
        self.assertEqual(r.client.calls, ['check:base','base','base','base','check:coder','coder'])
        r.client.calls.clear()
        second = await r.launch(original=first)
        await r.task
        self.assertEqual(r.client.calls, ['check:coder','coder','check:base','base','base'])
        self.assertEqual(r.client.model, 'base')
        with db() as conn:
            self.assertEqual(conn.execute('select status from workflows where id=?',(second,)).fetchone()[0],'success')
            events = [json.loads(x[0]) for x in conn.execute('select payload from telemetry where trace_id=?',(second,))]
            self.assertEqual([e['metadata']['model'] for e in events if e['agent_id']=='coding' and e['event_type'] in ('start','finish')], ['coder','coder'])
        os.environ['AGENTPULSE_LOCAL_MODELS']=''
        with self.assertRaises(HTTPException):
            await r.launch(original=first)

    async def test_invalid(self):
        for plan in [{'coding':'cloud-test'},{'bad':'coder'},{'research':'unknown'}]:
            with self.assertRaises(HTTPException) as error:
                await self.runner.launch('test', models=plan)
            self.assertEqual(error.exception.status_code,422)

    async def test_legacy_and_duplicates(self):
        r = self.runner
        run = await r.launch('test',key='one')
        await r.task
        self.assertEqual(await r.launch('test',key='one'),run)
        with self.assertRaises(HTTPException) as error:
            await r.launch('test',key='one',models={'research':'coder'})
        self.assertEqual(error.exception.status_code,409)
        self.assertEqual(r.client.calls,['check:base']+['base']*6)

    async def test_comparison(self):
        from backend.agentpulse.recovery import recoveries
        async def reply(*args):
            return 'Complete step.', dict(prompt_eval_count=70, eval_count=30)
        r = self.runner
        r.client.chat = reply
        base = await r.launch('benchmark')
        await r.task
        failed = await r.launch('benchmark',failure={'agent':'coding','kind':'timeout'})
        await r.task
        await r.launch(original=failed)
        await r.task
        with db() as conn:
            row = recoveries(conn,'local',60)['items'][0]
            self.assertEqual(row['diagnosis']['category'],'injected_timeout')
            self.assertTrue(row['comparable'])
            self.assertEqual(row['baseline']['id'],base)
            self.assertEqual(row['baseline']['tokens']-row['retry']['tokens'],300)
            self.assertEqual(row['tokens'],700)
            self.assertFalse(recoveries(conn,'external',60)['items'])

    async def scenario(self, reason, enabled=True, partial=False, both=False):
        from backend.agentpulse.ollama import InferenceError
        class Engine(Fake):
            async def chat(self, system, payload, stream):
                self.calls.append(self.model)
                if self.model == 'coder' or both:
                    if partial:
                        await stream('Already visible')
                    raise InferenceError(reason, 'Test error')
                return 'Complete step.', dict(prompt_eval_count=15,eval_count=10)
        r=self.runner
        r.client=Engine()
        run=await r.launch('routing',models={'orchestrator':'coder'},fallback=enabled)
        await r.task
        with db() as conn:
            events=[json.loads(x[0]) for x in conn.execute('select payload from telemetry where trace_id=?',(run,))]
        return next(e for e in events if e['event_type']=='finish')

    async def test_missing_primary(self):
        event=await self.scenario('missing_model')
        self.assertEqual(event['status'],'success')
        self.assertEqual(event['metadata']['model'],'base')
        self.assertEqual(event['metadata']['primary_model'],'coder')
        self.assertEqual(event['input_tokens'],15)

    async def test_timeout_usage_unknown(self):
        event=await self.scenario('timeout')
        self.assertEqual(event['status'],'success')
        self.assertIsNone(event['input_tokens'])
        self.assertIsNone(event['output_tokens'])

    async def test_no_fallback(self):
        for reason,enabled,partial in [('timeout',True,True),('missing_model',False,False),('provider',True,False),('invalid_output',True,False)]:
            event=await self.scenario(reason,enabled,partial)
            self.assertEqual(event['status'],'failed')
            self.assertNotIn('fallback_reason',event['metadata'])
            self.assertEqual(self.runner.client.calls,['check:coder','coder'])

    async def test_bounded(self):
        event=await self.scenario('timeout',both=True)
        self.assertEqual(event['status'],'failed')
        self.assertEqual(self.runner.client.calls,['check:coder','coder','check:base','base'])

    async def test_preserve_backup(self):
        r=self.runner
        first=await r.launch('test',models={'coding':'coder'},fallback=True,
                             failure={'agent':'coding','kind':'timeout'})
        await r.task
        second=await r.launch(original=first)
        await r.task
        with db() as conn:
            plans=[json.loads(row[0]) for row in conn.execute('select model from local_runs')]
            self.assertEqual(plans[0],plans[1])
            self.assertEqual(plans[1]['_backup'],'base')
            self.assertNotEqual(first,second)
            self.assertEqual(len(plans),2)

    async def test_fallback_request_identity(self):
        r = self.runner
        await r.launch('test', key='same', models={'coding':'coder'}, fallback=True)
        await r.task
        with self.assertRaises(HTTPException) as error:
            await r.launch('test', key='same', models={'coding':'coder'}, fallback=False)
        self.assertEqual(error.exception.status_code, 409)
