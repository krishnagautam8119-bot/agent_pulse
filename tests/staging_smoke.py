"""Public staging only. No form submission, accounts, credentials or data writes."""
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
origin='https://agentpulse-staging.onrender.com'
with sync_playwright() as api:
    browser=api.chromium.launch(channel='chrome',headless=True)
    context=browser.new_context()
    page=context.new_page()
    errors=[]
    page.on('pageerror',lambda _:errors.append('javascript'))
    def guard(route):
        r=route.request
        if r.method!='GET' or not r.url.startswith(origin+'/'):
            return route.abort()
        return route.continue_()
    page.route('**/*',guard)
    for path,status in [('/api/health',200),('/api/config',200),('/api/profile',401),('/api/dashboard',401)]:
        r=context.request.get(origin+path,timeout=120000,max_redirects=0)
        assert r.status==status,(path,r.status)
        if path=='/api/config':
            cfg=r.json()
            assert cfg['standalone'] is False and cfg['key'].startswith('sb_publishable_') and urlsplit(cfg['url']).scheme=='https'
        if path=='/api/health':assert r.json()['status']=='operational'
        print(path,status)
    for path,label in [('/','Sign In'),('/signup','Create your account'),('/console#overview','Welcome back')]:
        assert page.goto(origin+path,timeout=60000).status==200
        page.get_by_text(label,exact=True).first.wait_for(timeout=20000)
        assert not page.locator('.shell').count()
        print(path,'rendered')
    assert not errors
    browser.close()
