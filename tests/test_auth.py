"""Use synthetic Auth responses. PostgreSQL cases require a disposable local fixture."""
import os
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from backend.agentpulse.main import app
from backend.agentpulse import cloud
from sdk.client import Client


class Access(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, AGENTPULSE_STANDALONE='0',
                                    SUPABASE_URL='https://auth.invalid', SUPABASE_PUBLISHABLE_KEY='mock'))
        self.c = self.enterContext(TestClient(app))

    def test_missing_and_rejected(self):
        for path in ('dashboard', 'profile', 'workflows', 'local/health', 'gemini/health', 'recovery'):
            self.assertEqual(self.c.get('/api/'+path).status_code, 401)
        with patch.object(httpx.AsyncClient, 'get', return_value=httpx.Response(401)):
            self.assertEqual(self.c.get('/api/profile', headers={'Authorization':'Bearer invalid'}).status_code, 401)
            with self.c.websocket_connect('/ws') as ws:
                ws.send_text('Bearer invalid')
                with self.assertRaises(WebSocketDisconnect):
                    ws.receive_json()

    def test_expiry(self):
        import json, base64
        uid=str(uuid4())
        claims=dict(sub=uid, role='authenticated', exp=int(time.time())-10)
        payload=base64.urlsafe_b64encode(json.dumps(claims).encode()).decode()
        result=httpx.Response(200,request=httpx.Request('GET','https://auth.invalid'),
                              json=dict(id=uid,email_confirmed_at='verified'))
        with patch.object(httpx.AsyncClient, 'get', return_value=result):
            self.assertEqual(self.c.get('/api/profile',headers={'Authorization':'Bearer x.'+payload+'.x'}).status_code,401)
        with patch.object(cloud,'verify',return_value=(None,time.time()+.2,'')):
            with self.c.websocket_connect('/ws') as ws:
                ws.send_text('Bearer short')
                ws.receive_json()
                with self.assertRaises(WebSocketDisconnect):
                    ws.receive_json()

    def test_demo_boundary(self):
        self.c.headers['Authorization']='Demo '+'a'*64
        for route in ('local/launch','gemini/launch','telemetry','codex/launch','local/retry/id'):
            self.assertEqual(self.c.post('/api/'+route).status_code,403)
        self.assertEqual(self.c.post('/api/copilot', json=dict(question='test', use_model=True)).status_code,403)
        trace=self.c.get('/api/workflows').json()[0]['id']
        self.c.headers['Authorization']='Demo '+'b'*64
        self.assertEqual(self.c.get('/api/traces/'+trace).status_code,404)


@unittest.skipUnless(os.getenv('AP_TEST_SOCKET'), 'requires disposable PostgreSQL on private socket')
class Tenants(unittest.TestCase):
    def setUp(self):
        import psycopg
        host=os.environ['AP_TEST_SOCKET']
        assert host.startswith('/') and ' ' not in host
        a,b=str(uuid4()),str(uuid4())
        self.other=b
        admin=self.enterContext(psycopg.connect(host=host,port=54985,dbname='postgres',user='postgres',autocommit=True))
        admin.execute('insert into auth.users values (%s),(%s)',(a,b))
        self.addCleanup(admin.execute,'delete from auth.users where id in (%s,%s)',(a,b))
        self.enterContext(patch.dict(os.environ,AGENTPULSE_STANDALONE='0',
            AGENTPULSE_DATABASE_URL=f'host={host} port=54985 dbname=postgres user=agentpulse_api',
            AGENTPULSE_ALLOWED_USERS=a, AGENTPULSE_DAILY_LIMIT='1'))
        async def identity(token):
            return {'a':a,'b':b}[token],time.time()+30,token
        self.enterContext(patch.object(cloud,'verify',identity))
        self.c=self.enterContext(TestClient(app))
        self.c.headers['Authorization']='Bearer a'
        self.b={'Authorization':'Bearer b'}

    def test_isolation(self):
        c=self.c
        self.assertEqual(c.get('/api/profile').json()['full_name'],'a')
        self.assertTrue(c.patch('/api/profile',json={'dark':True}).json()['dark'])
        self.assertIsNone(c.get('/api/profile',headers=self.b).json()['dark'])
        with c.websocket_connect('/ws') as wa, c.websocket_connect('/ws') as wb:
            wa.send_text('Bearer a')
            wb.send_text('Bearer b')
            wa.receive_json()
            wb.receive_json()
            for label,ws,headers in [('first',wa,{}),('second',wb,self.b)]:
                data=Client.event(trace_id=label,span_id='span',workflow_id='same',agent_id='agent',
                                  event_type='finish',status='failed',metadata={'output':label})
                self.assertEqual(c.post('/api/telemetry',json=data,headers=headers).status_code,202)
                self.assertEqual(ws.receive_json()['trace_id'],label)
        for env in ('local','external'):
            for route in ('dashboard','analytics','workflows','traces','incidents','agents','recovery'):
                self.assertEqual(c.get('/api/'+route+'?environment='+env).status_code,200)
        path='/api/traces/first?environment=external'
        self.assertIn('first',c.get(path).json()['spans'][0]['output'])
        self.assertEqual(c.get(path,headers=self.b).status_code,404)
        self.assertEqual(c.patch('/api/incidents/first:span:execution',json={'status':'resolved'},headers=self.b).status_code,404)
        self.assertEqual(c.post('/api/local/retry/first',headers=self.b).status_code,403)
        self.assertEqual(c.post('/api/gemini/launch',headers=self.b,json={'task':'x'}).status_code,403)
        self.assertEqual(c.post('/api/local/retry/first').status_code,409)
        self.assertEqual(c.post('/api/local/launch',json={'task':'x'}).status_code,429)

    def test_background_and_recovery(self):
        from backend.agentpulse.ollama import Ollama
        async def check(self):
            pass
        async def chat(self,*args,**kwargs):
            return 'Synthetic evidence', {'prompt_eval_count':10,'eval_count':3}
        self.enterContext(patch.object(Ollama,'check',check))
        self.enterContext(patch.object(Ollama,'chat',chat))
        os.environ['AGENTPULSE_DAILY_LIMIT']='8'
        c=self.c
        def wait(run):
            for _ in range(60):
                record=c.get('/api/traces/'+run+'?environment=local').json()
                if record['workflow']['status']!='running':
                    return record
                time.sleep(.05)
            self.fail('run timed out')
        first=c.post('/api/local/launch',json={'task':'report','failure':{'agent':'coding'}}).json()['trace_id']
        self.assertEqual(wait(first)['workflow']['status'],'failed')
        self.assertEqual(c.get('/api/traces/'+first+'?environment=local',headers=self.b).status_code,404)
        # Even with permission to execute, another tenant cannot recover this run.
        original=os.environ['AGENTPULSE_ALLOWED_USERS']
        with patch.dict(os.environ,AGENTPULSE_ALLOWED_USERS=original+','+self.other):
            self.assertEqual(c.post('/api/local/retry/'+first,headers=self.b).status_code,409)
        retry=c.post('/api/local/retry/'+first).json()['trace_id']
        self.assertEqual(wait(retry)['workflow']['status'],'success')
        self.assertEqual(c.get('/api/recovery').json()['successes'],1)
        self.assertEqual(c.get('/api/recovery',headers=self.b).json()['items'],[])
        self.assertEqual(c.get('/api/dashboard?environment=local').status_code,200)

    def test_six_provider_permissions_and_cloud_outputs(self):
        from backend.agentpulse import codex, providers
        from backend.agentpulse.main import spaces
        self.assertEqual(set(providers.PROVIDERS), {'gemini','claude','perplexity','grok'})
        for module in (providers, codex):
            self.enterContext(patch.object(module, 'configuration', return_value='Configured'))
            self.enterContext(patch.object(module, 'execute', return_value=('synthetic answer', 3, 4)))
        os.environ['AGENTPULSE_DAILY_LIMIT']='10'
        c=self.c
        c.get('/api/profile')
        for slug in ('codex', *providers.PROVIDERS, 'local'):
            with self.subTest(provider=slug):
                url=f'/api/{slug}/launch'
                self.assertEqual(c.post(url,json={'task':'test'},headers=self.b).status_code,403)
                self.assertEqual(c.post(url,json={'task':'test'},headers={'Authorization':'Demo '+'d'*64}).status_code,403)
                if slug=='local':
                    continue  # Approved Ollama path runs in test_background_and_recovery.
                spaces[os.environ['AGENTPULSE_ALLOWED_USERS']].calls.clear()
                res=c.post(url,json={'task':'test'})
                self.assertEqual(res.status_code,200)
                path='/api/traces/'+res.json()['trace']+'?environment=external'
                self.assertIn('synthetic answer',c.get(path).json()['spans'][0]['output'])
                self.assertEqual(c.get(path,headers=self.b).status_code,404)
        self.assertEqual(providers.execute.await_count,4)
        self.assertEqual(codex.execute.await_count,1)
