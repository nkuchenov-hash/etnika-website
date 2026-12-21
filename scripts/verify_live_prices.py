#!/usr/bin/env python3
"""Verify December base-only tariffs; archived sets must remain inaccessible."""
import os
import re
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Error as PlaywrightError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
OUT.mkdir(exist_ok=True)
LIVE = "--local" not in sys.argv
BUILD = re.search(r'<meta name="etnika-build" content="([^"]+)"', (ROOT / "site/index.html").read_text()).group(1)
BASE = "https://nkuchenov-hash.github.io/etnika-website/site/" if LIVE else (ROOT / "site/index.html").as_uri()
BOOKING = "https://n1268189.yclients.ru/"
MATRIX = {
    "Белый": {"weekday": (2800, 4000, 7200), "weekend": (3400, 4800, 8800)},
    "Красный": {"weekday": (3600, 4800, 8800), "weekend": (4200, 5600, 9600)},
    "Чёрный": {"weekday": (3600, 4800, 8800), "weekend": (4200, 5600, 9600)},
    "Бежевый": {"weekday": (3600, 4800, 8800), "weekend": (4200, 5600, 9600)},
}
def number(value):
    return int("".join(c for c in value if c.isdigit()))

def get_build(page):
    for attempt in range(12 if LIVE else 1):
        url = BASE + (f"?build={BUILD}&pricing={os.getenv('GITHUB_RUN_ID','local')}&attempt={attempt}" if LIVE else "")
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_load_state("load", timeout=45000)
            if page.locator('meta[name="etnika-build"]').get_attribute("content") == BUILD:
                page.wait_for_function("() => !!document.querySelector('#etnika-review-flow > #etnika-prices-clear #etnika-tariff-host[data-initialized=true]')", timeout=15000)
                page.evaluate("() => document.fonts.ready")
                return
        except PlaywrightError as error:
            print(f"Navigation attempt {attempt+1}: {error}",flush=True)
            if not LIVE:
                raise
        time.sleep(3)
    raise AssertionError("Wrong deployed build")

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    for width, height in ((1920,1080),(1581,904),(1366,768),(1200,800),(768,1024),(390,844),(360,800)):
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        get_build(page)
        section = page.locator('#etnika-prices-clear[data-tariff-build="anna-v24"]')
        host = section.locator('#etnika-tariff-host[data-initialized="true"]')
        host.wait_for(timeout=15000)
        section.scroll_into_view_if_needed()
        assert host.locator("#base-panel").is_visible()
        assert not host.locator(".format-switch").is_visible(), "Thematic sets must not be offered"
        assert not host.locator("#set-panel").is_visible()
        assert host.locator("[data-bg]:visible").count() == 5
        if width <= 760:
            boxes = host.locator("[data-bg]:visible").evaluate_all("a=>a.map(e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})")
            rows = [sum(round(b["y"]) == y for b in boxes) for y in sorted({round(b["y"]) for b in boxes})]
            assert rows == [2, 2, 1] and all(b["w"] >= 65 and b["h"] >= 44 for b in boxes), boxes
        assert host.locator("[data-min]:visible").count() == 3
        assert host.locator("[data-day]:visible").count() == 2
        assert number(host.locator("#total").inner_text()) == 4000, "Default: white, weekday, 45 min"
        assert host.locator('#book').get_attribute('href') == BOOKING
        for img in host.locator('#base-panel img').all():
            img.evaluate("async e=>{e.loading='eager';await e.decode()}")
            assert img.evaluate("e=>e.complete && e.naturalWidth>0"), "Unloaded tariff photo"
        details=host.locator('#base-panel details')
        assert details.get_attribute('open') is not None, 'Inclusions must be expanded by default'
        assert details.locator('li:visible').count()==13
        for background, filename in (("Белый","tariff-white-approved.webp"),("Бежевый","tariff-beige-approved.webp")):
            img=host.locator(f'[data-bg="{background}"] img')
            assert img.get_attribute("src") == "assets/extra/"+filename
            assert img.evaluate("e=>e.naturalWidth>=1500 && e.naturalHeight>=2000"), "Approved original must load"
        def verify_photo_alignment():
            geometry = host.evaluate("""e=>{
                const r=e.shadowRoot, box=s=>r.querySelector(s).getBoundingClientRect();
                const css=s=>getComputedStyle(r.querySelector(s));
                const photos=[...r.querySelectorAll('#base-panel .backdrop .image')].map(e=>e.getBoundingClientRect());
                const gallery=box('#base-panel .backdrops');
                return {galleryWidth:gallery.width,galleryHeight:gallery.height,
                        galleryBottom:gallery.bottom,bookingBottom:box('#base-panel .booking').bottom,
                        ratios:photos.map(p=>p.height/p.width),heights:photos.map(p=>p.height),
                        columns:css('#base-panel .tariff-base-included ul').columnCount,
                        listFont:parseFloat(css('#base-panel .tariff-base-included ul').fontSize),
                        recommendationPadding:parseFloat(css('#base-panel .tariff-recommendation').paddingTop),
                        orderPadding:parseFloat(css('#base-panel .booking .order').paddingTop),
                        headingGap:parseFloat(css('#base-panel .scene h2').marginBottom)};
            }""")
            assert .63 <= geometry['galleryHeight']/geometry['galleryWidth'] <= .81, geometry
            assert all(.90 <= ratio <= 1.50 for ratio in geometry['ratios']), geometry
            assert max(geometry['heights'])-min(geometry['heights'])<=2, geometry
            assert geometry['columns']=='2' and geometry['listFont']>=18, geometry
            assert geometry['recommendationPadding']>=16 and geometry['orderPadding']>=32 and geometry['headingGap']>=38, geometry
            print(f"PHOTO BALANCE {width}x{height}: {geometry}",flush=True)
        if width>1000:
            verify_photo_alignment()
        for background, days in MATRIX.items():
            host.locator(f'[data-bg="{background}"]').click()
            assert host.locator('[data-bg][aria-pressed="true"]').count() == 1
            assert host.locator('#selected-bg').inner_text().endswith(background.lower() + " фон")
            assert host.locator('#duration-ideas').inner_text().strip()
            for day, expected in days.items():
                host.locator(f'[data-day="{day}"]').click()
                assert host.locator('[data-day][aria-pressed="true"]').count() == 1
                for index, minutes in enumerate(("30","45","90")):
                    host.locator(f'[data-min="{minutes}"]').click()
                    assert host.locator('[data-min][aria-pressed="true"]').count() == 1
                    assert number(host.locator('#total').inner_text()) == expected[index], (background,day,minutes)
                    assert number(host.locator(f'[data-min="{minutes}"] .price').inner_text()) == expected[index]
                    assert f"{minutes} минут" in host.locator('#selected-bg-meta').inner_text()
                    assert ("1 человек" if minutes=="30" else "до 4 человек" if minutes=="45" else "до 6 человек") in host.locator('#selected-bg-meta').inner_text()
                    assert not host.locator('#set-panel').is_visible()
                    assert host.locator('#book').get_attribute('href') == BOOKING
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"), "Page overflows viewport"
        host.locator('[data-bg="Голубой"]').click()
        assert host.locator('[data-bg][aria-pressed="true"]').count() == 1
        assert host.locator('#selected-bg').inner_text().endswith('голубой фон')
        assert host.locator('#total').inner_text() == 'По запросу'
        assert host.locator('#book').get_attribute('href') == '#etnika-contacts-source'
        host.locator('[data-bg="Белый"]').click()
        assert host.locator('#book').get_attribute('href') == BOOKING
        sets = page.locator('#etnika-special-sets')
        expected_photos = (2, 3, 4, 5, 6, 7, 9)
        assert sets.locator('.ss-dot:visible').count() == len(expected_photos)
        assert not sets.locator('img[src$="new-year-20261221-01.webp"], img[src$="new-year-20261221-08.webp"]').count()
        for index, asset in enumerate(expected_photos):
            sets.locator('.ss-dot').nth(index).click(timeout=10000)
            active_photo = sets.locator('.ss-card[aria-pressed="true"] img')
            assert active_photo.get_attribute('src').endswith(f'new-year-20261221-{asset:02}.webp')
            assert active_photo.evaluate('img=>img.decode().then(()=>img.naturalWidth>0)')
            assert active_photo.evaluate('img=>getComputedStyle(img).objectFit') == 'cover'
            assert active_photo.evaluate('img=>Math.abs(img.clientWidth / img.clientHeight - 0.8) < 0.015')
        sets.locator('.ss-dot').first.click()
        section.scroll_into_view_if_needed()
        if width>1000:
            verify_photo_alignment()
        page.screenshot(path=str(OUT/f"etnika-live-prices-{width}x{height}.png"))
        section.screenshot(path=str(OUT/f"etnika-live-prices-section-{width}x{height}.png"))
        assert details.get_attribute("open") is not None, "Changing tariff choices must leave inclusions open"
        details.locator("summary").click()
        assert details.get_attribute("open") is None
        details.locator("summary").click()
        assert details.get_attribute("open") is not None
        assert details.locator("li:visible").count()==13
        assert not errors, errors
        print(f"PASS {width}x{height}: 24 price combinations, background photos, booking URL, inclusions, archived sets hidden",flush=True)
        page.close()
    browser.close()
