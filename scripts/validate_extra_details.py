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
            print(f"PASS {width}x{height}: extra services absent; tariffs and sets retained", flush=True)
            page.close()
        browser.close()
finally:
    server.shutdown()
