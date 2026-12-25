"""Run after building, with Playwright and Chrome installed. Auth and profile are mocked."""
import base64
import json
import os
import socket
import threading
import time
from unittest.mock import patch
import uvicorn
from playwright.sync_api import sync_playwright
from backend.agentpulse.main import app
from tests.guest_reset import check_reset

def run():
    with socket.socket() as sock, sync_playwright() as api:
        sock.bind(('127.0.0.1',0))
        origin='http://127.0.0.1:'+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(app, log_level='error', access_log=False))
        threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True).start()
        browser=api.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        page.set_default_timeout(5000)
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        user=dict(id='00000000-0000-4000-8000-000000000001',email='person@example.invalid',
                  user_metadata={'full_name':'Test Person'},app_metadata={'provider':'email'},role='authenticated')
        def enc(obj):
            return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip('=')
        token=enc({'alg':'HS256'})+'.'+enc({'sub':user['id'],'exp':int(time.time())+3600})+'.YWJj'
        state=dict(refreshes=0)
        def route(r):
            path=r.request.url
            if '/api/config' in path:
                failure = state.pop('config_failure', None)
                if failure == 'offline':
                    return r.abort('internetdisconnected')
                if failure:
                    return r.fulfill(status=503 if failure == 'unavailable' else 200, json={})
                return r.fulfill(json=dict(standalone=False,url=origin,key='sb_publishable_mock'))
            if '/api/profile' in path:
                if state.pop('expire',False):
                    return r.fulfill(status=401,json={'detail':'expired'})
                return r.fulfill(json=dict(full_name='Test Person',provider='ollama',dark=False,onboarded=r.request.method=='PATCH'))
            if '/auth/v1/authorize' in path:
                return r.fulfill(content_type='text/html',body='Mock consent')
            if '/auth/v1/signup' in path:
                assert r.request.post_data_json['data']['full_name']=='Test Person'
                if state.pop('duplicate',False):
                    return r.fulfill(status=422,json=dict(error_code='user_already_exists',message='Already registered'))
                return r.fulfill(json=user)
            if '/auth/v1/verify' in path:
                assert r.request.post_data_json['type']=='recovery'
                assert r.request.post_data_json['token_hash']=='mock-email-hash'
            if '/auth/v1/token' in path or '/auth/v1/verify' in path:
                if 'grant_type=refresh_token' in path:
                    state['refreshes']+=1
                    if state.pop('revoked',False):
                        return r.fulfill(status=400,json=dict(error_code='refresh_token_not_found',message='Session expired'))
                if state.pop('limit',False):
                    return r.fulfill(status=429,json=dict(error_code='over_request_rate_limit',message='rate limited'))
                if state.pop('invalid',False):
                    return r.fulfill(status=400,json=dict(error_code='invalid_credentials',message='Invalid login credentials'))
                return r.fulfill(json=dict(access_token=token,refresh_token='test',expires_in=3600,token_type='bearer',user=user))
            if '/auth/v1/logout' in path or '/auth/v1/recover' in path:
                return r.fulfill(json={})
            if '/auth/v1/user' in path:
                return r.fulfill(json=user)
            if '/api/' in path and 'Bearer' in r.request.headers.get('authorization',''):
                return r.fulfill(status=503,json={'detail':'Offline test'})
            return r.continue_()
        page.route('**/*',route)
        def fits():
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), page.url
        def click(text):
            page.get_by_text(text,exact=True).first.click()
        page.emulate_media(reduced_motion='reduce')
        for failure in ('offline', 'unavailable', 'malformed'):
            page.goto('about:blank')
            state['config_failure'] = failure
            page.goto(origin+'/console#traces')
            page.get_by_text('Could not load Tracevilo.', exact=False).wait_for()
            assert not page.locator('form').count()
            page.get_by_role('button', name='Retry', exact=True).click()
            page.get_by_text('Welcome back', exact=True).wait_for()
            assert page.url == origin+'/console#traces'
        print('PASS offline, 503 and malformed configuration recovery with deep link')
        page.goto(origin)
        page.get_by_text('Retry from Coding', exact=True).wait_for()
        assert 'Tracevilo' in page.title()
        assert page.locator('html').get_attribute('data-theme') == 'light'
        assert page.get_by_label('Play simulation').count() == 1
        for section in ('Product', 'Features', 'Integrations', 'Documentation'):
            page.get_by_role('button', name=section, exact=True).click()
            assert page.evaluate('document.activeElement.id') == section
        assert page.locator('.providers-line .provider-mark').count()==6
        page.get_by_label('Use dark theme').click()
        page.reload()
        page.get_by_label('Use light theme').wait_for()
        page.get_by_label('Use light theme').click()
        page.get_by_label('Restart simulation').focus()
        page.keyboard.press('Tab')
        assert page.locator('.sim-map button').first.evaluate('b=>b===document.activeElement')
        page.locator('.sim-map [role=tooltip]').first.wait_for()
        page.keyboard.press('Escape')
        page.locator('.sim-map [role=tooltip]').first.wait_for(state='hidden')
        page.keyboard.press('Enter')
        page.get_by_text('Router · Complete',exact=True).wait_for()
        assert page.locator('.sim-map button[data-state=Blocked]').count() == 2
        click('Retry from Coding')
        page.get_by_text('Recovered · 3 results reused', exact=True).wait_for(timeout=7000)
        assert page.locator('button[data-state=Reused]').count() == 3
        page.get_by_label('Pause simulation').click()
        assert page.get_by_role('link', name='Launch interactive demo').get_attribute('href') == '/console?demo#network/showcase'
        page.emulate_media(reduced_motion='no-preference')
        print('PASS brand, navigation, reduced motion, theme persistence and selective recovery preview')
        for width in (320,360,375,390,430,768,1024,1280,1920,1440):
            page.set_viewport_size({'width':width,'height':850})
            page.goto(origin)
            page.get_by_text('Sign In',exact=True).wait_for()
            fits()
            assert page.evaluate("performance.getEntriesByType('resource').filter(r=>r.name.endsWith('.js')).length")==1
            click('Get Started')
            page.get_by_label('Full name').wait_for()
            fits()
        click('Create account')
        assert page.locator('form:invalid').count()==1
        page.fill('[name=name]','Test Person')
        page.fill('[name=email]',user['email'])
        page.fill('[name=password]','test-only-value')
        click('Create account')
        page.get_by_text('Open the verification',exact=False).wait_for()
        page.goto(origin+'/auth/callback?code=mock-verification')
        click('Skip')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        click('Get Started')
        state['duplicate']=True
        page.fill('[name=name]','Test Person')
        page.fill('[name=email]',user['email'])
        page.fill('[name=password]','test-only-value')
        click('Create account')
        page.get_by_text('Open the verification',exact=False).wait_for()
        click('Back to sign in')
        click('Forgot password?')
        page.fill('[name=email]',user['email'])
        click('Send reset link')
        page.get_by_text('If your account exists',exact=False).wait_for()
        # Supabase can fall back to Site URL. Preserve the SDK's recovery intent.
        page.goto(origin+'/?code=mock-recovery')
        page.get_by_text('Choose a new password').wait_for()
        page.fill('[name=password]','updated-test-value')
        click('Update password')
        click('Skip')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/signin')
        click('Forgot password?')
        page.fill('[name=email]',user['email'])
        click('Send reset link')
        page.get_by_text('If your account exists',exact=False).wait_for()
        page.goto(origin+'/auth/reset?code=direct-callback')
        page.get_by_text('Choose a new password').wait_for()
        page.fill('[name=password]','direct-test-value')
        click('Update password')
        click('Skip')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/auth/reset?code=missing-verifier')
        page.get_by_text('missing the original verifier',exact=False).wait_for()
        assert page.url==origin+'/auth/reset'
        page.goto(origin+'/signin')
        page.goto(origin+'/auth/reset#error=access_denied&error_code=otp_expired')
        page.get_by_text('This link expired',exact=False).wait_for()
        assert page.url==origin+'/auth/reset'
        page.goto(origin+'/signin')
        # Recovery from a completely separate browser storage partition.
        page=browser.new_page()
        page.set_default_timeout(5000)
        page.route('**/*',route)
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto(origin+'/auth/reset#token_hash=mock-email-hash&type=recovery')
        page.get_by_text('Choose a new password').wait_for()
        assert page.url==origin+'/auth/reset'
        page.fill('[name=password]','another-test-value')
        click('Update password')
        click('Skip')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/console#overview')
        page.fill('[name=email]',user['email'])
        page.fill('[name=password]','test-only-value')
        state['invalid']=True
        click('Sign in')
        page.get_by_text('Invalid login credentials',exact=False).wait_for()
        state['limit']=True
        click('Sign in')
        page.get_by_text('Too many requests',exact=False).wait_for()
        click('Sign in')
        click('Skip')
        state['expire']=True
        page.reload()
        click('Skip')
        assert state['refreshes']==1
        state.update(expire=True,revoked=True)
        page.reload()
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/console')
        page.fill('[name=email]',user['email'])
        page.fill('[name=password]','test-only-value')
        click('Sign in')
        click('Skip')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/console#traces/example')
        page.get_by_text('Welcome back').wait_for()
        click('Continue with Google')
        page.wait_for_url('**/auth/v1/authorize?**')
        assert 'provider=google' in page.url
        page.goto(origin+'/auth/callback?code=mock-google')
        page.wait_for_url('**/console#traces/example')
        page.get_by_label('Profile menu').click()
        click('Sign out')
        page.get_by_text('Sign In',exact=True).wait_for()
        page.goto(origin+'/console')
        click('Try Interactive Demo ↗')
        page.get_by_text('Exit showcase',exact=True).wait_for()
        click('Exit showcase')
        assert page.locator('[aria-label="Environment"] option').count()==1
        page.get_by_role('button', name='Hide inspector').click()
        assert not page.locator('.inspector').count()
        page.get_by_role('button', name='Center Research', exact=True).click()
        page.locator('.inspector h2',has_text='Research').wait_for()
        page.get_by_label('Fit to view').click()
        page.get_by_label('Demo scenario').select_option('success')
        click('Launch Workflow')
        click('Inject Failure')
        page.get_by_role('button',name='Retry',exact=True).wait_for(timeout=9000)
        click('Retry')
        page.wait_for_function("Array.from(document.querySelectorAll('button')).some(b=>b.textContent.trim()==='Launch Workflow'&&!b.disabled)",timeout=12000)
        check_reset(page)
        page.locator('aside nav a[href="#workflows"]').click()
        more=page.get_by_role('button',name='Show more workflows',exact=False)
        more.wait_for()
        assert page.locator('main .task-link').count()==50
        more.click()
        assert page.locator('main .task-link').count()>50
        page.get_by_label('Workflow outcome').select_option('failed')
        page.locator('aside nav a[href="#integrations"]').click()
        page.get_by_text('Sign in for provider integrations',exact=False).wait_for()
        assert not errors,errors
        print('Mock registration, recovery email, login, onboarding, logout, deep link, guest and responsive checks passed')
        browser.close()
        server.should_exit=True

if __name__=='__main__':
    with patch.dict(os.environ, SUPABASE_URL='',AGENTPULSE_STANDALONE='0',SUPABASE_PUBLISHABLE_KEY=''):
        run()
