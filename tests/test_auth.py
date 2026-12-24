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
        self.ids={'a':a,'b':b,'c':str(uuid4())}
        admin=self.enterContext(psycopg.connect(host=host,port=54985,dbname='postgres',user='postgres',autocommit=True))
        admin.execute('insert into auth.users values (%s),(%s)',(a,b))
        admin.execute('insert into auth.users values (%s)',(self.ids['c'],))
        self.enterContext(patch.dict(os.environ,AGENTPULSE_STANDALONE='0',
            AGENTPULSE_DATABASE_URL=f'host={host} port=54985 dbname=postgres user=agentpulse_api',
            AGENTPULSE_ALLOWED_USERS=a, AGENTPULSE_DAILY_LIMIT='1'))
        async def identity(token):
            return self.ids[token],time.time()+30,token
        self.enterContext(patch.object(cloud,'verify',identity))
        from contextlib import ExitStack
        self.server=self.enterContext(ExitStack())
        self.c=self.server.enter_context(TestClient(app))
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

    def test_three_concurrent_workspaces(self):
        from concurrent.futures import ThreadPoolExecutor
        def seed(key):
            h={'Authorization':'Bearer '+key}
            prefs={'full_name':'Tester '+key,'provider':{'a':'gemini','b':'claude','c':'grok'}[key]}
            self.assertEqual(self.c.patch('/api/profile',headers=h,json=prefs).status_code,200)
            event=Client.event(trace_id='trace-'+key,workflow_id='job-'+key,span_id='shared',
                               agent_id='analytics',event_type='finish',status='success',
                               duration_ms=123,estimated_cost=.04,metadata={'output':'report-'+key})
            self.assertEqual(self.c.post('/api/telemetry',headers=h,json=event).status_code,202)
        with ThreadPoolExecutor(max_workers=3) as executor:
            list(executor.map(seed,self.ids))
        guest={'Authorization':'Demo '+'e'*64}
        self.assertEqual(self.c.post('/api/demo/reset',headers=guest).status_code,200)
        self.assertEqual(self.c.get('/api/workflows?environment=external',headers=guest).json(),[])
        from contextlib import ExitStack
        with ExitStack() as stack:
            sockets={}
            for k in self.ids:
                ws=stack.enter_context(self.c.websocket_connect('/ws'))
                ws.send_text('Bearer '+k)
                ws.receive_json()
                sockets[k]=ws
            for k in self.ids:
                seed(k)
                self.assertEqual(sockets[k].receive_json()['trace_id'],'trace-'+k)
            for k in self.ids:
                h={'Authorization':'Bearer '+k}
                p=self.c.get('/api/profile',headers=h).json()
                self.assertEqual(p['full_name'],'Tester '+k)
                self.assertEqual(p['provider'],{'a':'gemini','b':'claude','c':'grok'}[k])
                data=self.c.get('/api/analytics?environment=external',headers=h).json()
                self.assertEqual([w['id'] for w in data['workflows']],['job-'+k])
                self.assertEqual(data['recent'][0]['duration_ms'],123)
                self.assertAlmostEqual(data['recent'][0]['estimated_cost'],.04)
                for target in self.ids:
                    result=self.c.get('/api/traces/trace-'+target+'?environment=external',headers=h)
                    self.assertEqual(result.status_code,200 if k==target else 404)

    def test_role_and_policies(self):
        import psycopg
        for k in self.ids:
            self.c.get('/api/profile',headers={'Authorization':'Bearer '+k})
        with psycopg.connect(os.environ['AGENTPULSE_DATABASE_URL'],autocommit=True) as conn:
            self.assertEqual(conn.execute("select rolsuper,rolbypassrls from pg_roles where rolname=current_user").fetchone(),(False,False))
            self.assertEqual(conn.execute("select count(*) from agentpulse.profiles").fetchone()[0],0)
            with conn.transaction():
                conn.execute("select set_config('agentpulse.uid',%s,true)",(self.ids['a'],))
                self.assertEqual(conn.execute('select full_name from agentpulse.profiles').fetchall(),[('a',)])
                self.assertEqual(conn.execute("update agentpulse.profiles set dark=true where owner=%s",(self.other,)).rowcount,0)
                for statement in ("update agentpulse.profiles set owner=%s", "insert into agentpulse.workflows(owner,id) values(%s,'foreign')"):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                        conn.execute(statement,(self.other,))
                with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                    conn.execute('select id from auth.users')
                with self.assertRaises(psycopg.errors.InsufficientPrivilege),conn.transaction():
                    conn.execute('update agentpulse.telemetry set payload=null')
            self.assertEqual(conn.execute('select count(*) from agentpulse.profiles').fetchone()[0],0)

    def test_outage_sanitized(self):
        import psycopg
        with patch.object(cloud,'pool',side_effect=psycopg.OperationalError('private diagnostic')):
            r=self.c.get('/api/profile')
            self.assertEqual(r.status_code,503)
            self.assertNotIn('private diagnostic',r.text)
        self.assertEqual(self.c.get('/api/profile').status_code,200)

    def test_user_limits(self):
        os.environ['AGENTPULSE_DAILY_LIMIT']='20'
        with patch.dict(os.environ,AGENTPULSE_PROVIDERS='claude'):
            self.assertEqual(self.c.get('/api/gemini/health').status_code,403)
        for _ in range(4):
            self.assertEqual(self.c.post('/api/local/retry/absent').status_code,409)
        self.assertEqual(self.c.post('/api/local/retry/absent').status_code,429)

    def test_lifespan_restart(self):
        from backend.agentpulse.main import spaces
        self.c.patch('/api/profile',json={'full_name':'Before restart'})
        event=Client.event(trace_id='persist',span_id='step',workflow_id='persist',
                           agent_id='tester',event_type='finish',status='success',
                           metadata={'output':'retained'})
        self.assertEqual(self.c.post('/api/telemetry',json=event).status_code,202)
        self.server.close()
        self.assertFalse(spaces)
        with TestClient(app,headers={'Authorization':'Bearer a'}) as restarted:
            self.assertEqual(restarted.get('/api/profile').json()['full_name'],'Before restart')
            path='/api/traces/persist?environment=external'
            self.assertIn('retained',restarted.get(path).json()['spans'][0]['output'])
            self.assertEqual(restarted.get(path,headers=self.b).status_code,404)


class Deployment(unittest.TestCase):
    def test_render_guard(self):
        for flag,value in [('AGENTPULSE_HOSTED','1'),('RENDER','true')]:
            with patch.dict(os.environ,{flag:value,'AGENTPULSE_STANDALONE':'1','SUPABASE_URL':''}):
                self.assertFalse(cloud.standalone())

    def test_public_config_and_untrusted_input(self):
        with patch.dict(os.environ,AGENTPULSE_STANDALONE='0',SUPABASE_PUBLISHABLE_KEY='private-placeholder'):
            with TestClient(app) as client:
                self.assertEqual(client.get('/api/config').json()['key'],'')
                self.assertEqual(client.post('/api/local/launch',json={'user_id':'irrelevant'}).status_code,401)
                self.assertEqual(client.post('/api/demo/launch',headers={'Authorization':'Demo '+'f'*64},
                                             json={'label':'x'*161}).status_code,422)
                self.assertEqual(client.get('/api/dashboard?environment=local',headers={'Host':'untrusted.invalid'}).status_code,400)
