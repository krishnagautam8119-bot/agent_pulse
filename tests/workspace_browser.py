"""Local-only Chrome integration. Synthetic Auth, simulated model, real API and disposable PG."""
import asyncio
import json
import os
from pathlib import Path
import socket
import threading
import time
from unittest.mock import patch
from uuid import uuid4

import psycopg
import uvicorn
from playwright.sync_api import sync_playwright
from backend.agentpulse import cloud
from backend.agentpulse.main import app
from backend.agentpulse.ollama import Ollama

folder=Path(os.environ.get('QA_RESULTS','.runtime/qa'))
folder.mkdir(exist_ok=True,parents=True)
uid=str(uuid4())
host=os.environ['AP_TEST_SOCKET']
assert host.startswith('/') and ' ' not in host
user=dict(id=uid,email='alex@example.invalid',user_metadata={'full_name':'Alex Morgan'},
          app_metadata={'provider':'email'},role='authenticated')

async def verify(token):
    assert token=='mock-session'
    return uid,time.time()+600,'Alex Morgan'

async def ready(self):
    pass

async def chat(self,*args,**kwargs):
    await asyncio.sleep(.06)
    return 'Review the checklist, validate the build and record release evidence.',dict(prompt_eval_count=60,eval_count=12)

def exercise(browser,origin):
    page=browser.new_page(viewport={'width':1440,'height':960})
    page.add_init_script("window.WebSocket=class extends WebSocket{constructor(...args){super(...args);window.qaSocket=this}}")
    page.set_default_timeout(6000)
    errors=[]
    recoveries=[]
    sockets=[]
    page.on('pageerror',lambda e:errors.append(type(e).__name__))
    page.on('console',lambda e:errors.append(e.type) if e.type=='error' and 'status of 403' not in e.text else None)
    page.on('response',lambda r:errors.append(r.status) if r.status>=400 else None)
    page.on('requestfailed',lambda r:errors.append('network') if 'ABORTED' not in str(r.failure) else None)
    page.on('websocket',lambda ws:sockets.append(ws))
    def route(r):
        path=r.request.url
        assert path.startswith(origin+'/')
        if '/api/recovery?environment=external' in path:
            recoveries.append(True)
        for slug in ('claude','gemini','codex','grok','perplexity'):
            if path==origin+'/api/'+slug+'/health':
                return r.fulfill(json=dict(model='QA '+slug,status='Configured',busy=False))
            if path==origin+'/api/'+slug+'/launch':
                assert r.request.post_data_json['task']=='Test '+slug
                return r.fulfill(json=dict(answer='Response from '+slug,trace='fixture',inputs=20,outputs=10,ms=55))
        if '/auth/v1/token' in path:
            return r.fulfill(json=dict(access_token='mock-session',refresh_token='mock-refresh',expires_in=3600,token_type='bearer',user=user))
        if '/auth/v1/logout' in path:
            return r.fulfill(json={})
        if '/auth/v1/user' in path:
            return r.fulfill(json=user)
        return r.continue_()
    page.route('**/*',route)
    def click(text):
        page.get_by_text(text,exact=True).first.click()
    def shot(name):
        page.wait_for_timeout(250)
        page.screenshot(path=folder/(name+'.png'))
    def login():
        page.fill('[name=email]',user['email'])
        page.fill('[name=password]','synthetic-input')
        click('Sign in')
    def nav(name):
        page.locator('aside nav a[href="#'+name+'"]').click()
        page.wait_for_url('**#'+name)
        page.locator('main h1').wait_for()
    page.goto(origin)
    page.get_by_text('Sign In',exact=True).wait_for()
    shot('landing')
    click('Sign In')
    page.get_by_text('Welcome back').wait_for()
    shot('signin')
    login()
    page.get_by_text('Welcome to Tracevilo').wait_for()
    shot('onboarding')
    click('Skip')
    page.get_by_text('Start collecting execution evidence').wait_for()
    assert not recoveries
    from sdk.client import Client
    sdk=Client(origin,token='mock-session')
    event=Client.event(trace_id='sdk-release',span_id='step',workflow_id='planned',agent_id='reporting',
                       event_type='finish', status='success',estimated_cost=.013,metadata={'label':'SDK release record'})
    assert sdk.send(event) and not sdk.send(event)
    assert not recoveries
    page.get_by_text('SDK release record',exact=True).first.wait_for()
    page.goto(origin)
    click('Open Dashboard')
    page.get_by_label('Profile menu').wait_for()
    page.evaluate("location.hash='workflows'")
    page.locator('main .task-link').first.wait_for()
    page.get_by_label('Search workflows').fill('SDK release')
    assert page.locator('main .task-link').count()==1
    nav('overview')
    page.get_by_label('Profile menu').click()
    click('Account settings')
    page.fill('[name=name]','   ')
    click('Save preferences')
    page.get_by_text('Enter your full name.',exact=True).wait_for()
    page.fill('[name=name]','Morgan Lee')
    page.select_option('[name=provider]','claude')
    click('Save preferences')
    page.get_by_text('Preferences saved.').wait_for()
    page.get_by_label('Profile menu').click()
    nav('integrations')
    assert page.locator('.integrations textarea').first.get_attribute('aria-label')=='Claude task'
    shot('integrations')
    for name in ('Claude','Gemini','Codex','Grok','Perplexity'):
        field=page.get_by_label(name+' task',exact=True)
        card=page.locator('.panel').filter(has=field)
        card.get_by_text('Check configuration →').click()
        card.get_by_text('Configured',exact=True).wait_for()
        field.fill('Test '+name.lower())
        click('Run '+name)
        card.get_by_text('Response from '+name.lower()).wait_for()
    assert not recoveries
    page.reload()
    profile_button=page.get_by_role('button',name='MO Profile menu',exact=True)
    profile_button.wait_for()
    assert profile_button.inner_text()=='MO'
    nav('settings')
    click('Open account')
    page.get_by_text('Morgan Lee',exact=True).wait_for()
    click('Account settings')
    assert page.input_value('[name=provider]')=='claude'
    click('Security')
    page.fill('[name=password]','synthetic-replacement')
    click('Change password')
    page.get_by_text('Password updated.').wait_for()
    page.get_by_label('Profile menu').click()
    with patch.dict(os.environ,AGENTPULSE_ALLOWED_USERS=''):
        page.get_by_label('Environment',exact=True).select_option('local')
        click('New workflow')
        page.get_by_text('Provider access requires owner approval.',exact=False).first.wait_for()
        assert page.get_by_text('Run locally').is_disabled()
        page.keyboard.press('Escape')
        page.get_by_label('Environment',exact=True).select_option('external')
    assert errors.count(403)>=1
    errors[:]=[e for e in errors if e!=403]
    page.get_by_label('Environment',exact=True).select_option('local')
    click('New workflow')
    click('Generate a startup launch plan')
    page.locator('.fault-config select').first.select_option('coding')
    click('Run locally')
    page.get_by_text('Selective retry',exact=True).first.wait_for()
    click('Selective retry')
    page.get_by_text('Export Markdown',exact=True).first.wait_for()
    shot('network')
    for button in ('Zoom in','Zoom out','Fit to view'):
        page.get_by_label(button,exact=True).click()
    page.locator('.flow-node').first.click()
    for item,ext in [('Export Markdown','.md'),('Export JSON','.json')]:
        with page.expect_download() as saved:
            click(item)
        assert saved.value.suggested_filename.endswith(ext)
        assert 'checklist' in saved.value.path().read_text()
    nav('overview')
    page.get_by_label('Time range').select_option('10080')
    shot('overview')
    page.get_by_label('Global search and command palette').click()
    page.locator('dialog input').fill('Analytics')
    page.keyboard.press('Escape')
    page.get_by_role('button',name='Notifications').click()
    page.keyboard.press('Escape')
    nav('analytics')
    shot('analytics')
    nav('traces')
    page.get_by_label('Filter traces').fill('coding')
    page.get_by_label('Status filter').select_option('failed')
    page.get_by_label('Sort traces').select_option('duration')
    page.locator('.trace-results summary').first.click()
    click('Inspect waterfall →')
    page.locator('.payload-tabs').wait_for()
    shot('traces')
    nav('replay')
    page.get_by_label('Replay workflow').select_option(index=1)
    page.get_by_label('Playback speed').select_option('0.5')
    click('Play')
    page.locator('.markers button').last.click()
    shot('replay')
    nav('recovery')
    page.locator('.recovery-kpis').wait_for()
    shot('recovery')
    nav('copilot')
    page.locator('.chat-form input').fill('What failed?')
    page.locator('.chat-form input').press('Enter')
    page.locator('.evidence').first.wait_for()
    nav('settings')
    if page.get_by_label('Use light theme').first.is_visible():
        page.get_by_label('Use light theme').first.click()
    page.get_by_label('Use dark theme').first.click()
    page.wait_for_timeout(250)
    nav('overview')
    shot('dark')
    page.get_by_label('Use light theme').first.click()
    # Wait for an actual socket reconnect, independent of navigation.
    before=len(sockets)
    page.evaluate("window.qaSocket.close()")
    page.wait_for_timeout(1800)
    assert len(sockets)>before
    print('PASS authenticated account, local workflow, retry, exports, filters, Copilot and reconnect',flush=True)
    issues=[]
    routes=page.locator('aside nav a').evaluate_all("items=>items.map(a=>a.hash)")
    assert len(routes)==12
    for width,height in [(320,700),(360,800),(375,812),(390,844),(414,896),(1366,768),(1536,864),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]:
        page.set_viewport_size({'width':width,'height':height})
        for route_name in routes:
            page.evaluate('h=>location.hash=h',route_name)
            page.wait_for_timeout(160)
            assert page.locator('main h1').is_visible(),(width,route_name)
            if page.evaluate("document.documentElement.scrollWidth>innerWidth+1 || [...document.querySelectorAll('.topbar button,.topbar select')].some(b=>b.getBoundingClientRect().right>innerWidth+1)"):
                issues.append((width,route_name))
            if width==390 and route_name=='#overview':
                shot('mobile')
                page.get_by_label('Open navigation').click()
                page.locator('aside.mobile-open').wait_for()
                page.keyboard.press('Escape')
        print('12 routes at',width,flush=True)
    print('layout issues',issues,'unexpected errors',errors,flush=True)
    page.get_by_label('Profile menu').click()
    click('Sign out')
    page.get_by_text('Sign In',exact=True).wait_for()
    page.go_back()
    page.wait_for_timeout(350)
    assert not page.locator('.shell').count()
    page.goto(origin+'/console#workflows')
    login()
    page.locator('main .task-link').first.wait_for()
    assert not issues and not errors
    print('PASS logout, back navigation and re-login persistence')

with socket.socket() as sock, psycopg.connect(host=host,port=54985,user='postgres',dbname='postgres',autocommit=True) as admin:
    admin.execute('INSERT INTO auth.users VALUES (%s)',(uid,))
    sock.bind(('127.0.0.1',0))
    origin='http://127.0.0.1:'+str(sock.getsockname()[1])
    with patch.dict(os.environ,SUPABASE_URL=origin,SUPABASE_PUBLISHABLE_KEY='sb_publishable_mock',
                    AGENTPULSE_DATABASE_URL=f'host={host} port=54985 dbname=postgres user=agentpulse_api',
                    AGENTPULSE_ALLOWED_USERS=uid,AGENTPULSE_PROVIDERS='ollama'),patch.object(cloud,'verify',verify),patch.object(Ollama,'check',ready),patch.object(Ollama,'chat',chat):
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='error'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            with sync_playwright() as api:
                browser=api.chromium.launch(channel='chrome',headless=True)
                exercise(browser,origin)
                browser.close()
        finally:
            server.should_exit=True
            thread.join(timeout=5)
