#!/usr/bin/env python3
"""Check all four typography concepts on the isolated, published review page."""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports"; OUT.mkdir(exist_ok=True)
LIVE="--local" not in sys.argv
BASE="https://nkuchenov-hash.github.io/etnika-website/site/typography-preview.html" if LIVE else (ROOT/"site/typography-preview.html").as_uri()
PHRASES={
 "p23":"А что, если всё получится?",
 "p24":"Фото, на которых вы точно себе понравитесь",
 "p25":"Пульт. Зеркало. Вы творите",
 "p26":"Фэшн. Блоги. Фотоискусство. Вы",
}
def check(page,label):
    assert page.locator('meta[name="robots"]').get_attribute("content")=="noindex,nofollow"
    for key,expected in PHRASES.items():
        section=page.locator("#"+key)
        phrase=section.locator(".phrase")
        actual=" ".join(phrase.inner_text().split())
        assert actual.casefold()==expected.casefold(),(key,actual)
        if key in ('p25','p26'):
            assert actual==actual.upper(),(key,'Expected uppercase visual typography',actual)
        for img in section.locator("img").all():
            img.evaluate("async e=>{await e.decode()}")
            assert img.evaluate("e=>e.naturalWidth>0")
        assert section.evaluate("e=>e.scrollWidth<=e.clientWidth+2"),"Overflow "+key
        section.screenshot(path=str(OUT/f"etnika-live-typography-{key}-{label}.png"))
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+2")
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1440,900),(1920,1080),(390,844),(360,800)]:
        page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1)
        for attempt in range(10 if LIVE else 1):
            resp=page.goto(BASE+(f"?check={os.getenv('GITHUB_SHA','manual')}&a={attempt}" if LIVE else ""),wait_until="domcontentloaded")
            if page.locator("#p26").count()==1:break
            time.sleep(3)
        page.evaluate("() => document.fonts.ready")
        check(page,f"{w}x{h}")
        if w==1440:
            page.locator('[data-device="mobile"]').click()
            assert page.locator("main.phone").count()==1
            check(page,"phone-mode")
        print(f"PASS {w}x{h} all four isolated typography compositions",flush=True)
        page.close()
    browser.close()
