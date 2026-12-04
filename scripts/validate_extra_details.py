#!/usr/bin/env python3
"""Browser regression: removed extra services must remain absent."""
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)
PORT = 18764
handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
thread = Thread(target=server.serve_forever, daemon=True)
thread.start()

try:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        for width, height in [(1920,1080),(1366,768),(390,844)]:
            page = browser.new_page(viewport={"width":width,"height":height})
            page.goto(f"http://127.0.0.1:{PORT}/site/index.html", wait_until="domcontentloaded")
            assert page.locator("#etnika-extra").count() == 0
            assert page.get_by_role("heading", name="Дополнительные услуги", exact=True).count() == 0
            assert page.locator("#etnika-prices-clear").count() == 1
            assert page.locator("#etnika-special-sets").count() == 1
            assert page.locator("#etnika-faq-tariffs").count() == 1
            assert page.evaluate("() => document.querySelector('#etnika-prices-clear').nextElementSibling.id") == "etnika-special-sets"
            page.evaluate("() => document.fonts.ready")
            gallery = page.locator("#etnika-special-sets")
            def geometry():
                return gallery.evaluate("""s => {
                    const selectors = ['.ss-controls','.ss-story-slot','.ss-meta[data-ss-current]','.ss-prices','.ss-book','.ss-stack','.ss-photo-nav'];
                    const rect = el => {const r=el.getBoundingClientRect();return [r.x+scrollX,r.y+scrollY,r.width]};
                    return [rect(s),[s.offsetHeight],...selectors.map(q=>rect(s.querySelector(q)))];
                }""")
            initial = geometry()
            for index, expected in enumerate(("Portfolio","Party Day")):
                assert gallery.locator(".ss-count").inner_text() == f"{index+1:02d} / 02"
                assert gallery.locator(".ss-story[data-ss-current] .ss-title").inner_text() == expected
                assert gallery.locator(".ss-book").get_attribute("href") == "https://n1268189.yclients.com/"
                gaps = gallery.locator(".ss-story[data-ss-current]").evaluate("""s => {
                    const title=s.querySelector('.ss-title').getBoundingClientRect();
                    const caption=s.querySelector('.ss-caption').getBoundingClientRect();
                    const list=s.querySelector('.ss-features').getBoundingClientRect();
                    return [caption.top-title.bottom,list.top-caption.bottom];
                }""")
                assert all(19 <= gap <= 35 for gap in gaps), (width,height,index,gaps)
                measured = geometry()
                assert all(abs(a-b)<=1 for row1,row2 in zip(initial,measured) for a,b in zip(row1,row2)), (width,height,index,initial,measured)
                gallery.locator(".ss-next").evaluate("e => e.click()")
            assert gallery.locator(".ss-count").inner_text() == "01 / 02"
            gallery.locator(".ss-dot").nth(2).evaluate("e => e.click()")
            assert gallery.locator('.ss-card[data-position="0"]').get_attribute("data-photo") == "2"
            gallery.locator(".ss-dot").first.evaluate("e => e.click()")
            gallery.screenshot(path=str(REPORTS/f"extra-details-special-sets-{width}x{height}.png"))
            print(f"PASS {width}x{height}: both launch sets have stable geometry; photo navigation works; extras absent", flush=True)
            page.close()
        browser.close()
finally:
    server.shutdown()
