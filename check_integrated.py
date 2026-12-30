"""Run after building frontend. Loopback-only fixture with no real model calls."""
import os, json, tempfile, socket, time, threading
from pathlib import Path
from unittest.mock import patch
import httpx, uvicorn
from playwright.sync_api import sync_playwright


def ollama(request):
    if request.url.path == '/api/tags':
        return httpx.Response(200,json={'models':[{'name':'base'}]})
    assert request.url.path=='/api/chat'
    assert json.loads(request.content)['model']=='base'
    return httpx.Response(200,json={'done':True,'done_reason':'stop','message':{'content':'{"answer":["Test result."]}'},'prompt_eval_count':70,'eval_count':30})


def test(origin):
    with sync_playwright() as pw, httpx.Client(base_url=origin, trust_env=False) as api:
        browser=pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM') or None)
        page=browser.new_page(viewport={'width':1366,'height':850})
        page.set_default_timeout(6000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(origin+'/console#overview')
        page.get_by_label('Environment',exact=True).select_option('local')
        page.get_by_role('button',name='New workflow',exact=True).first.click()
        page.locator('.routing summary').click()
        page.locator('.routing select').nth(3).select_option('coder')
        page.locator('.backup-choice input').check()
        page.locator('.composer textarea').fill('Integration fixture')
        with page.expect_response('**/api/local/launch') as response:
            page.get_by_role('button',name='Run locally').click()
        assert response.value.status==202, response.value.text()

        def finished(result,status='success'):
            key=result['trace_id']
            for _ in range(100):
                trace=api.get('/api/traces/'+key+'?environment=local').raise_for_status().json()
                if trace['workflow']['status']!='running':
                    assert trace['workflow']['status']==status,trace['workflow']
                    return trace
                time.sleep(.05)
            raise TimeoutError(key)
        run=finished(response.value.json())
        meta=next(s['inference'] for s in run['spans'] if s['agent_id']=='coding')
        assert (meta['primary_model'],meta['model'],meta['fallback_reason'])==('coder','base','missing_model')
        print('Browser launch and fallback verified')
        def launch(**params):
            return api.post('/api/local/launch',json=dict(task='Benchmark',**params)).raise_for_status().json()
        finished(launch())
        failed=launch(failure={'agent':'coding','kind':'timeout'})
        trace=finished(failed,'failed')
        assert trace['incidents'][0]['evidence']['source']=='local'
        retried=api.post('/api/local/retry/'+failed['trace_id']).raise_for_status().json()
        assert len(finished(retried)['spans'])==3
        row=api.get('/api/recovery?environment=local').raise_for_status().json()['items'][0]
        assert row['comparable'] and row['avoided']==3 and row['tokens']==700
        page.goto(origin+'/console#recovery')
        page.reload()
        page.locator('.retry-value input').first.fill('2')
        page.get_by_text('$0.0006 less',exact=True).first.wait_for()
        if os.getenv('QA_CAPTURE'):
            page.screenshot(path=os.environ['QA_CAPTURE'],full_page=True)
        page.goto(origin+'/console#incidents/'+failed['trace_id'])
        page.locator('.diagnostic').first.wait_for()
        assert 'Controlled test' in page.locator('.diagnostic').first.inner_text() or 'successful retry' in page.locator('.diagnostic').first.inner_text()
        assert not errors,errors
        print('Retry, benchmark, dashboard estimate and incident view verified')
        browser.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, patch.dict(os.environ,dict(
            AGENTPULSE_STANDALONE='1',SUPABASE_URL='',AGENTPULSE_DB=str(Path(tmp)/'test.db'),
            AGENTPULSE_MODEL='base',AGENTPULSE_LOCAL_MODELS='coder')):
        from backend.agentpulse import main
        assert main.standalone() and (main.dist/'index.html').is_file()
        main.local.client.transport=httpx.MockTransport(ollama)
        sock.bind(('127.0.0.1',0))
        server=uvicorn.Server(uvicorn.Config(main.app,log_level='warning',access_log=False))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started: break
                time.sleep(.05)
            test('http://127.0.0.1:'+str(sock.getsockname()[1]))
        finally:
            server.should_exit=True
            thread.join(5)
