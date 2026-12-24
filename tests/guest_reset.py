"""Exercise the real guest API in a fresh simulation without refreshing the page."""
from urllib.parse import unquote, urljoin

from playwright.sync_api import expect


def check_reset(page):
    def nav(key):
        page.locator(f'aside nav a[href="#{key}"]').click()

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    nav('incidents')
    expect(button('Acknowledge')).to_be_visible()
    nav('network')
    button('Reset demo').click()
    # Hold dashboard reads across reset and navigation. Other requests, including
    # the actual incident writes, go straight to the server.
    held = []
    pattern = '**/api/dashboard?*'
    hold = held.append
    page.route(pattern, hold)
    with page.expect_response('**/api/demo/reset') as reset:
        page.locator('.reset-dialog .primary').click()
    assert reset.value.status == 200
    page.wait_for_url('**#overview')
    nav('incidents')
    expect(page.locator('main h1')).to_have_text('Incidents')
    if button('Acknowledge').is_visible():
        with page.expect_response('**/api/incidents/*') as stale:
            button('Acknowledge').click()
        raise AssertionError(f'Pre-reset incident still actionable, HTTP {stale.value.status}')
    expect(page.get_by_text('Loading workspace…')).to_be_visible()
    assert held, 'expected a dashboard refresh after reset'
    page.unroute(pattern, hold)
    for route in held:
        route.continue_()

    def update(name, status):
        with page.expect_response('**/api/incidents/*') as saved:
            button(name).click()
        assert saved.value.status == 200, (name, saved.value.status)
        assert saved.value.json()['status'] == status
        # Check the exact persisted row, not an unrelated seeded resolved badge.
        demo = saved.value.request.all_headers()['authorization']
        assert demo.startswith('Demo ')
        rows = page.request.get(urljoin(page.url, '/api/incidents?environment=demo'),
                                headers={'Authorization': demo}, max_redirects=0)
        assert rows.status == 200
        incident_id = unquote(saved.value.url.rsplit('/', 1)[1])
        assert any(str(row['id']) == incident_id and row['status'] == status for row in rows.json())
        return incident_id

    incident = update('Acknowledge', 'acknowledged')
    expect(button('Acknowledge')).to_have_count(0)
    assert update('Resolve', 'resolved') == incident
    print('PASS delayed dashboard after guest reset, acknowledgement and resolution without refresh')
