#!/usr/bin/env python3
"""Verify the current editorial spread and process, including actual visible geometry."""
from pathlib import Path
import os, re, shutil, sys, time
from playwright.sync_api import sync_playwright, Error as PlaywrightError

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports"; OUT.mkdir(exist_ok=True)
LIVE="--live" in sys.argv
BUILD=re.search(r'<meta name="etnika-build" content="([^"]+)"',(ROOT/"site/index.html").read_text()).group(1)
URL="https://nkuchenov-hash.github.io/etnika-website/site/" if LIVE else (ROOT/"site/index.html").as_uri()
CHROME=shutil.which("google-chrome") or shutil.which("google-chrome-stable")
SOURCES=["assets/b02/series/about-181.webp","assets/b02/series/about-758.webp","assets/b02/series/about-188.webp","assets/b02/series/about-549.webp"]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,executable_path=CHROME) if CHROME else pw.chromium.launch(headless=True)
    for w,h in [(1600,900),(1440,900),(1366,768),(1920,1080),(2560,1080),(3440,1440),(1024,768),(390,844)]:
        page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1,has_touch=w<=760)
        for attempt in range(24 if LIVE else 1):
            try:
                url=URL+(f"?build={BUILD}&run={os.getenv('GITHUB_RUN_ID','local')}&attempt={attempt}" if LIVE else "")
                page.goto(url,wait_until="load",timeout=45000)
                if page.locator('meta[name="etnika-build"]').get_attribute("content")==BUILD:
                    page.wait_for_function("() => !!document.querySelector('#etnika-review-flow > #etnika-block-02-final #etnika-studio-features')")
                    page.evaluate("() => document.fonts.ready")
                    break
            except PlaywrightError:
                if not LIVE: raise
            if not LIVE or attempt==23: raise AssertionError("Wrong deployed build: "+BUILD)
            time.sleep(5)
        hero=page.locator("#etnika-hero")
        assert hero.get_attribute("data-static")=="true"
        assert hero.locator(".ec-slide:visible").count()==1
        assert hero.locator(".ec-photo").evaluate("async e=>{await e.decode();return e.naturalWidth>0}")
        hero.screenshot(path=str(OUT/f"etnika-hero-{'LIVE-' if LIVE else ''}{w}x{h}.png"))
        about=page.locator("#etnika-block-02-final")
        why=about.locator("#etnika-studio-features")
        assert why.count()==1 and why.is_visible()
        assert page.locator("#etnika-review-flow > #etnika-studio-features").count()==0
        photos=about.locator(".etnika-spread-photo img")
        assert photos.count()==4
        assert sorted(photos.evaluate_all("a=>a.map(e=>e.getAttribute('src'))"))==sorted(SOURCES)
        for img in photos.all():
            assert img.evaluate("async e=>{e.loading='eager';await e.decode();return e.naturalWidth>0}")
        metrics=about.evaluate("""a=>{
          const rect=e=>e.getBoundingClientRect(),ar=rect(a),wr=rect(a.querySelector('#etnika-studio-features')),intro=rect(a.querySelector('.etnika-about-intro'));
          return {width:document.documentElement.scrollWidth,white:getComputedStyle(a).backgroundColor,whyGap:wr.top-intro.bottom,whyInside:wr.bottom<=ar.bottom+2,
            photos:[...a.querySelectorAll('.etnika-spread-photo img')].map(e=>{const r=rect(e);return {w:r.width,h:r.height,left:r.left,right:r.right,ratio:e.naturalWidth/e.naturalHeight,fit:getComputedStyle(e).objectFit}}),
            body:[...a.querySelectorAll('.etnika-b02__description p,.etnika-b02__feature,.etnika-editorial-benefits summary,.etnika-editorial-benefits p')].map(e=>({size:parseFloat(getComputedStyle(e).fontSize),text:e.textContent.trim().slice(0,45)}))};
        }""")
        assert metrics["width"]<=w+3 and metrics["whyInside"] and metrics["white"]=="rgb(255, 255, 255)",metrics
        assert metrics["whyGap"]>=0 and metrics["whyGap"]<=max(220,h*.25),metrics
        assert all(x["w"]>0 and x["h"]>0 and x["left"]>=-2 and x["right"]<=w+2 for x in metrics["photos"]),metrics
        assert all(abs(x["w"]/x["h"]-x["ratio"])<.05 or x["fit"]=="contain" for x in metrics["photos"]),metrics
        assert all(x["size"]>=16 for x in metrics["body"]),metrics
        rows=why.locator(".etnika-editorial-benefits details")
        assert rows.count()==6
        for row in rows.all():
            row.locator("summary").click()
            assert row.get_attribute("open") is not None
            assert rows.locator("summary:visible").count()==6
            assert why.locator("details[open]").count()==1
        rows.last.locator("summary").click()
        assert why.locator("details[open]").count()==0
        page.add_style_tag(content="#etnika-site-header,#etnika-brand-flight{visibility:hidden!important}")
        about.screenshot(path=str(OUT/f"etnika-why-{'LIVE-' if LIVE else ''}{w}x{h}.png"))
        process=page.locator("#etnika-process-interactive")
        assert process.locator(".p27-title").all_text_contents()==["Знакомство","Первый кадр","Выбор","Съёмка","Результат"]
        assert process.locator(".p27-photo").count()==5
        assert all(process.locator(".p27-desc").all_text_contents())
        process.locator(".p27-title").first.click()
        process.locator(".epi-modal.open").wait_for(state="visible")
        page.keyboard.press("Escape")
        assert process.locator(".epi-modal.open").count()==0
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+3")
        print(f"PASS editorial About + Why + process {w}x{h}: {metrics}",flush=True)
        page.close()
    browser.close()
