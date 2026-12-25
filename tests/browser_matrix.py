from playwright.sync_api import sync_playwright
from pathlib import Path
import os

base = "http://127.0.0.1:" + str(int(os.environ["QA_PORT"]))
out = Path(".runtime/review")
out.mkdir(exist_ok=True)
with sync_playwright() as api:
    for engine in ("chrome", "webkit", "firefox"):
        b = (
            api.chromium.launch(channel="chrome")
            if engine == "chrome"
            else getattr(api, engine).launch()
        )
        p = b.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        p.set_default_timeout(8000)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)[:100]))
        p.route(
            "**/*",
            lambda r: (
                r.continue_() if r.request.url.startswith(base + "/") else r.abort()
            ),
        )
        p.goto(base)
        p.evaluate("document.fonts.ready")
        p.locator(".marketing").wait_for()
        assert p.locator("html").get_attribute("data-theme") == "light"
        p.locator(".sim-map button").first.focus()
        p.keyboard.press("Enter")
        p.get_by_text("Router · Complete").wait_for()
        p.get_by_text("Retry from Coding", exact=True).click()
        p.get_by_text("Recovered · 3 results reused").wait_for()
        assert p.locator("button[data-state=Reused]").count() == 3
        assert p.locator(".chip").first.evaluate("e=>e.getBBox().width") > 100
        p.get_by_text("Run again", exact=True).click()
        p.get_by_text("Coding timed out", exact=True).wait_for()
        assert p.locator("[data-state=Blocked][type=button]").count() == 2
        p.get_by_role("button", name="Documentation").click()
        if engine == "chrome":
            p.locator(".snippet button").click()
            p.get_by_text("Copied", exact=True).wait_for()
            code = p.locator(".snippet pre").inner_text()
            compile(code, "SDK example", "exec")
        p.get_by_label("Use dark theme").click()
        for w in (320, 360, 375, 390, 414, 768, 1024, 1280, 1366, 1440, 1536, 1920):
            p.set_viewport_size(dict(width=w, height=850))
            for route, selector in [
                ("/", ".marketing"),
                ("/signin", ".auth-main"),
                ("/console?demo#overview", ".chart"),
                ("/console?demo#network", ".flow-node"),
                ("/console?demo#traces", ".trace-name"),
            ]:
                p.goto(base + route)
                p.locator(selector).first.wait_for()
                p.evaluate("document.fonts.ready")
                assert p.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                ), (w, route)
        p.locator(".trace-results summary").first.click()
        p.get_by_text("Inspect waterfall →").first.click()
        p.locator(".payload-tabs").wait_for()
        p.screenshot(path=out / (engine + "-waterfall.png"))
        p.keyboard.press("Control+k")
        p.locator("dialog input").wait_for()
        p.keyboard.press("Escape")
        p.locator("dialog").first.wait_for(state="hidden")
        for mode in ["light", "dark"]:
            p.evaluate("m=>localStorage.setItem('ap-theme:guest',m)", mode)
            p.route(
                "**/api/dashboard**",
                lambda r: r.fulfill(
                    status=503, body="{}", content_type="application/json"
                ),
            )
            p.goto(base + "/console?demo#overview")
            p.reload()
            p.locator(".error button").first.wait_for()
            p.screenshot(path=out / (engine + "-" + mode + "-outage.png"))
            p.unroute("**/api/dashboard**")
            p.get_by_text("Retry", exact=True).first.click()
            p.locator(".chart").first.wait_for()
        print(
            engine,
            b.version,
            "PASS keyboard, retry, waterfall, responsive layout, theme and 503 recovery",
            errors,
            flush=True,
        )
        assert not errors
        b.close()
