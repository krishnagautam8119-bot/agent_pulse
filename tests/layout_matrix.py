import json
from playwright.sync_api import sync_playwright
from pathlib import Path
import os

base = "http://127.0.0.1:" + str(int(os.environ["QA_PORT"]))
out = Path(".runtime/review")
out.mkdir(exist_ok=True)
routes = "overview agents workflows analytics network traces incidents replay recovery copilot integrations settings network/showcase".split()
urls = ["/", "/signin", "/signup", "/auth/reset#error_code=otp_expired"] + [
    "/console?demo#" + r for r in routes
]
with sync_playwright() as a:
    b = a.chromium.launch(channel="chrome")
    p = b.new_page(reduced_motion="reduce")
    p.set_default_timeout(8500)
    issues = []
    links = set()
    errors = []
    checks = 0
    axe = {}
    p.on("pageerror", lambda e: errors.append(str(e)[:100]))
    p.route(
        "**/*",
        lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort(),
    )
    p.add_init_script(path=".runtime/review/node_modules/axe-core/axe.min.js")

    def load(url):
        if url.startswith("/console") and "/console" in p.url:
            p.evaluate("v=>location.hash=v", url.split("#")[1])
        else:
            p.goto(base + url)
        if "/console" in url:
            p.locator(
                '[data-page="' + url.split("#")[1].split("/")[0] + '"]'
            ).wait_for()
        elif url == "/":
            p.locator(".marketing").wait_for()
        else:
            p.locator(".auth-layout").wait_for()
        p.evaluate("document.fonts.ready")
        p.wait_for_timeout(90)

    for mode in ["dark", "light"]:
        p.set_viewport_size(dict(width=1440, height=900))
        p.goto(base)
        p.evaluate("m=>localStorage.setItem('ap-theme:guest',m)", mode)
        for url in urls:
            load(url)
            values = p.evaluate(
                """async()=>{let r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return r.violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,2).map(n=>[n.target,n.failureSummary])])}"""
            )
            axe[mode + url] = values
            links.update(
                p.eval_on_selector_all(
                    "a[href]", 'els=>els.map(e=>e.getAttribute("href"))'
                )
            )
            if values:
                print(mode, url, [(v[0], v[1]) for v in values], flush=True)
            (out / "axe.json").write_text(json.dumps(axe, indent=1))
        for w, h in [
            (1920, 1080),
            (1440, 900),
            (1280, 800),
            (1024, 768),
            (768, 1024),
            (414, 896),
            (1366, 768),
            (1536, 864),
            (390, 900),
            (375, 812),
            (360, 800),
            (320, 700),
        ]:
            p.set_viewport_size(dict(width=w, height=h))
            for url in urls:
                load(url)
                if w in (390, 1440) and url in ("/", "/signin"):
                    shot = out / (
                        mode + str(w) + ("-home" if url == "/" else "-login") + ".png"
                    )
                    p.screenshot(path=shot, animations="disabled")
                    reference = out / "approved" / shot.name
                    if (
                        reference.exists()
                        and reference.read_bytes() != shot.read_bytes()
                    ):
                        issues.append((mode, w, url, "visual baseline changed"))
                checks += 1
                info = p.evaluate("""()=>{const bad=[]; if(document.documentElement.scrollWidth>innerWidth+1)bad.push('document');
    for(let e of document.querySelectorAll('.marketing a,.marketing button,.sim-head,.sim-map,.topbar,.page-head,main h1,.auth-main input,.account-form,.flow,.marketing summary,.page-actions button,.auth-main button,.demo-strip,.headline,.panel,.panel-head,.sim-foot,.sim-map button,.nav-caption')) {
    const r=e.getBoundingClientRect();if(r.width&&(r.right>innerWidth+2||r.left< -2)&&!e.closest('.sidebar')&&!e.closest('.table-scroll'))bad.push(e.className+' '+e.textContent.slice(0,12))}
    if(document.body.innerText.includes('AgentPulse'))bad.push('branding');return bad}""")
                if info:
                    issues.append((mode, w, url, info[:6]))
            print("checked", mode, w, len(issues), flush=True)
    for href in sorted(links):
        if href.startswith("#"):
            if href[1:].split("/")[0] not in routes + ["content"]:
                errors.append(href)
        elif href.startswith("/"):
            if not p.request.get(base + href, max_redirects=0).ok:
                errors.append(href)
        else:
            errors.append(href)
    result = dict(
        viewports=checks,
        issues=issues,
        errors=errors,
        links=len(links),
        axe_pages=len(axe),
    )
    (out / "findings.json").write_text(json.dumps(result, indent=1))
    print(str(result)[:620])
    b.close()
    assert (
        checks == 408
        and not issues
        and not errors
        and len(axe) == 34
        and not any(axe.values())
    ), result
