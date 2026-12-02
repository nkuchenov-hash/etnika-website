#!/usr/bin/env python3
"""Check December homepage navigation, actual responsive layout and studio gallery."""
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
BUILD = re.search(r'<meta name="etnika-build" content="([^"]+)"',(ROOT/"site/index.html").read_text()).group(1)
BASE = "https://nkuchenov-hash.github.io/etnika-website/site/" if LIVE else (ROOT/"site/index.html").as_uri()
ORDER = ["etnika-hero","etnika-block-02-final","etnika-space-photo","etnika-stories","etnika-process-interactive","etnika-prices-clear","etnika-extra","etnika-faq-tariffs","etnika-gift","etnika-faq","etnika-reviews","etnika-contacts-source"]
BOOKING = "https://n1268189.yclients.com/"
STUDIO = [("0",4,"december-hall-mirror.jpg"),("1",3,"light-wide.webp"),("2",2,"december-hall-lounge.jpg"),("3",3,"props-shelf.webp"),("4",2,"mirror-studio.webp")]

def open_page(page):
    for attempt in range(12 if LIVE else 1):
        url = BASE + (f"?build={BUILD}&hero={os.getenv('GITHUB_RUN_ID','local')}&attempt={attempt}" if LIVE else "")
        try:
            page.goto(url,wait_until="domcontentloaded",timeout=45000)
            page.wait_for_load_state("load",timeout=45000)
            if page.locator('meta[name="etnika-build"]').get_attribute("content")==BUILD:
                page.wait_for_function("() => document.querySelectorAll('#etnika-review-flow > section').length >= 12")
                page.evaluate("() => document.fonts.ready")
                page.wait_for_timeout(400)
                return
        except PlaywrightError as error:
            print(f"Navigation attempt {attempt+1}: {error}",flush=True)
            if not LIVE:
                raise
        time.sleep(3)
    raise AssertionError("Wrong published build")

def check_image(img):
    img.evaluate("async e=>{e.loading='eager';await e.decode()}")
    assert img.evaluate("e=>e.naturalWidth>0 && e.naturalHeight>0"), "Unloaded image"

with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for width,height in ((1920,1080),(1440,900),(1366,768),(1024,768),(390,844),(360,800)):
        page=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1,reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        open_page(page)
        metrics=page.evaluate("""() => {
          const flow=document.getElementById('etnika-review-flow');
          const h=document.getElementById('etnika-hero'), r=h.getBoundingClientRect();
          const c=document.elementFromPoint(innerWidth/2,innerHeight/2);
          const logo=h.querySelector('.ec-brand').getBoundingClientRect(),heart=h.querySelector('.ec-love').getBoundingClientRect();
          return {order:[...flow.querySelectorAll(':scope > section')].map(e=>e.id),
           scrollY, top:r.top,bottom:r.bottom,center:c?.closest('section')?.id,
           header:document.getElementById('etnika-site-header')?.dataset.hero,
           studioLabel:document.querySelector('#etnika-site-header .esh__descriptor')?.textContent?.trim(),
           heartGap:heart.left-logo.right,heartRight:heart.right,overflow:document.documentElement.scrollWidth>innerWidth+2};
        }""")
        assert metrics["order"]==ORDER, metrics
        assert abs(metrics["scrollY"])<4 and metrics["top"]<=70 and metrics["bottom"]>=height*.85, metrics
        assert metrics["center"]=="etnika-hero" and metrics["header"]=="true",metrics
        assert metrics["studioLabel"]=="СТУДИЯ АВТОПОРТРЕТА",metrics
        assert metrics["heartGap"]>=(9 if width<=760 else 20) and metrics["heartRight"]<=width+2,metrics
        assert not metrics["overflow"], metrics
        hero=page.locator('#etnika-hero')
        assert hero.get_attribute('data-static')=="true"
        assert hero.locator('.ec-slide:visible').count()==1
        assert not hero.locator('.ec-controls').is_visible()
        assert hero.locator('.ec-book--primary').get_attribute('href')==BOOKING
        assert hero.locator('.ec-book--secondary').get_attribute('href')=='#etnika-process-interactive'
        check_image(hero.locator('.ec-photo'))
        assert hero.locator('.ec-slide--red.is-current').count()==1, 'Wrong static hero photograph'
        assert hero.locator('.ec-photo').evaluate("e=>e.currentSrc").endswith("hero-paper-mobile.jpg" if width<=760 else "hero-paper-wide.jpg")
        bottom=hero.locator('.ec-bottom').evaluate("""e=>{const b=e.getBoundingClientRect(),a=e.firstElementChild.getBoundingClientRect(),z=e.lastElementChild.getBoundingClientRect();return {left:a.left-b.left,right:b.right-z.right,bottom:Math.abs(a.bottom-z.bottom),align:getComputedStyle(e.lastElementChild).textAlign,hours:e.lastElementChild.textContent.trim(),cols:getComputedStyle(e).gridTemplateColumns.split(' ').length}}""")
        assert abs(bottom['left'])<=2 and abs(bottom['right'])<=2 and bottom['bottom']<=2 and bottom['cols']==2 and bottom['align']=='right' and '7 дней в неделю' in bottom['hours'],bottom
        print(f"PASS HERO {width}x{height}: red original, address left, hours right",flush=True)
        page.screenshot(path=str(OUT/f"etnika-live-first-screen-{width}x{height}.png"))
        stories=page.locator('#etnika-stories')
        cards=stories.locator('.story-card')
        assert cards.count()==8
        assert cards.locator('img').count()==8
        for img in cards.locator('img').all(): check_image(img)
        rects=cards.evaluate_all("nodes=>nodes.map(e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})")
        columns=2 if width<=650 else 4
        assert len({round(r["x"]) for r in rects})==columns,rects
        assert all(r["w"]>0 and r["h"]>0 for r in rects),rects
        stories.screenshot(path=str(OUT/f"etnika-live-stories-{width}x{height}.png"))
        space=page.locator('#etnika-space-photo')
        assert space.locator('.spf-main').is_visible()
        assert not space.locator('.spf-side').is_visible(),"Previous three-photo layout is visible"
        assert space.locator('.spf-tab:visible').count()==5
        for index,count,initial in STUDIO:
            space.locator(f'.spf-tab[data-index="{index}"]').click()
            assert space.locator('.spf-tab[aria-pressed="true"]').count()==1
            photo=space.locator('.spf-main-img')
            check_image(photo)
            assert photo.get_attribute('src').endswith(initial),(index,photo.get_attribute('src'))
            paths=[]
            for n in range(count):
                check_image(photo)
                paths.append(photo.get_attribute('src'))
                assert space.locator('.spf-counter').inner_text()==f"{n+1:02d} / {count:02d}"
                assert space.locator('.spf-main-title').inner_text().strip()
                space.locator('.spf-next').click()
            assert len(set(paths))==count,(index,paths)
            assert photo.get_attribute('src')==paths[0],(index,paths)
            space.locator('.spf-prev').click()
            assert photo.get_attribute('src')==paths[-1],(index,paths)
        space.locator('.spf-tab[data-index="0"]').click()
        assert space.locator('.spf-main-img').evaluate("e=>getComputedStyle(e).objectFit")=="contain"
        geometry=space.evaluate("""e=>{const r=s=>e.querySelector(s).getBoundingClientRect();const photo=r('.spf-photo-frame'), label=r('.spf-label'),bar=r('.spf-toolbar'),nav=r('.spf-nav');return {photoBottom:photo.bottom,labelTop:label.top,labelBottom:label.bottom,toolbarTop:bar.top,toolbarBottom:bar.bottom,navTop:nav.top,navWidth:nav.width,navScroll:e.querySelector('.spf-nav').scrollWidth,tabBoxes:[...e.querySelectorAll('.spf-tab')].map(t=>({x:t.getBoundingClientRect().left,right:t.getBoundingClientRect().right,w:t.getBoundingClientRect().width,h:t.getBoundingClientRect().height,sw:t.scrollWidth,cw:t.clientWidth}))}}""")
        assert geometry['labelTop']>=geometry['photoBottom']-1 and geometry['toolbarTop']>=geometry['photoBottom']-1,geometry
        assert geometry['navTop']>=max(geometry['toolbarBottom'],geometry['labelBottom'])-1,geometry
        assert geometry['navScroll']<=geometry['navWidth']+2,geometry
        assert all(t['x']>=-1 and t['right']<=width+1 and t['sw']<=t['cw']+2 and t['h']>=44 for t in geometry['tabBoxes']),geometry
        if width<=700:
            assert geometry['toolbarBottom']<=geometry['labelTop']+1,geometry
        assert page.evaluate("document.getElementById('etnika-review-flow').nextElementSibling?.id==='etnika-site-footer'")
        space.screenshot(path=str(OUT/f"etnika-live-space-{width}x{height}.png"))
        extra=page.locator('#etnika-extra')
        assert extra.locator('.ee-title').inner_text().strip()=="Дополнительные услуги"
        assert extra.locator('.ee-title').evaluate("e=>getComputedStyle(e).textTransform")=="none"
        assert extra.locator('.ee-title').evaluate("e=>parseFloat(getComputedStyle(e).fontSize)")<=36
        assert extra.locator('.ee-item:visible').count()==3
        assert not extra.locator('.ee-gallery').is_visible()
        extra.screenshot(path=str(OUT/f"etnika-live-extras-{width}x{height}.png"))
        process=page.locator('#etnika-process-interactive')
        assert process.locator('.p27-photo').count()==5
        assert process.locator('.p27-title').count()==5
        overlap=process.evaluate("""e=>e.querySelector('.p27-heading').getBoundingClientRect().bottom-Math.min(...[...e.querySelectorAll('.p27-photo')].map(x=>x.getBoundingClientRect().top))""")
        assert overlap<=2,overlap
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),"Horizontal overflow"
        assert not errors,errors
        print(f"PASS {width}x{height}: static hero, ordered sections, eight gallery photos, all 14 studio photographs, compact extras, process and viewport",flush=True)
        page.close()
    browser.close()
