"""Exercise the trusted offline fixture with Chrome and validate actual download contents."""
import csv
import json
import subprocess
import sys
from playwright.sync_api import sync_playwright

url = subprocess.check_output([sys.executable, '-m', 'tests.browser'], text=True).strip()
assert url.startswith('file:')
with sync_playwright() as api:
    browser = api.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width':1440, 'height':1000})
    downloads = []
    page.on('download', downloads.append)
    page.goto(url+'?native=1')
    page.wait_for_function("document.title.startsWith('PASS') || document.title.startsWith('FAIL')")
    assert page.title() == 'PASS',page.title()
    files = {d.suggested_filename.split('.')[-1]:d.path() for d in downloads}
    tid = json.loads(files['json'].read_text())['workflow']['id']
    assert tid in files['md'].read_text() and 'output' in files['md'].read_text()
    assert next(csv.DictReader(files['csv'].read_text().splitlines()))['retry_id'] == tid
    browser.close()
    print('PASS DOM, JSON, Markdown and CSV')
