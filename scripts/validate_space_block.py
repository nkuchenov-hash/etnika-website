#!/usr/bin/env python3
"""ETNIKA studio gallery: source provenance, photo overlays and responsive navigation."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site/index.html'
OUT = ROOT / 'reports'
EXPECTED = [('Зал 46 м²', 2), ('Лаунж-зона', 4), ('Реквизит', 8), ('Оборудование', 1)]

def static_checks():
    html = SITE.read_text(encoding='utf-8')
    match = re.search(r'<section id="etnika-space-photo"[^>]*>.*?</section>', html, re.S)
    assert match, 'Missing studio gallery'
    section = match.group()
    data = re.search(r'var sections=(\[.*?\]);', html[match.end():], re.S)
    assert data, 'Missing gallery data'
    groups = json.loads(data.group(1))
    assert [(g['name'], len(g['photos'])) for g in groups] == EXPECTED
    assert [p['image'] for p in groups[-1]['photos']] == ['assets/studio/december-mirror-beige.png']
    assert [p['position'] for p in groups[-1]['photos']] == ['50% 25%']
    assert groups[-2]['photos'][-1]['image'] == 'assets/studio/wardrobe-rental.webp'
    assert not (ROOT/'site/assets/studio/mirror-studio.webp').exists(), 'Permanently banned photo restored'
    assert 'mirror-studio.webp' not in html, 'Permanently banned photo referenced'
    assert section.count('class="spf-tab') == 4
    assert section.count('class="spf-main-img') == 0 and section.count('class="spf-img spf-main-img"') == 1
    assert 'class="spf-side"' not in section
    assert section.count('<svg viewBox="0 0 28 12"') == 2
    for g in groups:
        assert g['photos']
        for p in g['photos']:
            assert p['image'].startswith('assets/studio/') and (ROOT/'site'/p['image']).is_file(), p
            assert p['title'] and p['sub'], p
            if 'crop' in p:
                x,y,w,h = p['crop']
                assert min(x,y)>=0 and min(w,h)>0 and x+w<=1.00001 and y+h<=1.00001, p
                assert 'рагмент' in p['sub'] or 'ракурс' in p['sub'], p
    assert all('crop' not in p for p in groups[0]['photos'])
    assert len({(p['image'],tuple(p.get('crop',[]))) for g in groups for p in g['photos']}) == sum(len(g['photos']) for g in groups)
    return groups

def render_checks(groups):
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for width,height in [(1920,1080),(1440,900),(1366,768),(768,1024),(390,844),(375,667),(320,640)]:
            page = browser.new_page(viewport={'width':width,'height':height})
            page.goto(SITE.as_uri(),wait_until='domcontentloaded',timeout=45000)
            section = page.locator('#etnika-space-photo')
            section.scroll_into_view_if_needed()
            page.evaluate('() => document.fonts.ready')
            q = section.locator
            assert q('.spf-accent').is_visible()
            assert q('.spf-accent').evaluate("(e)=>getComputedStyle(e).color")=='rgb(239, 72, 85)'
            for idx,g in enumerate(groups):
                q('.spf-tab').nth(idx).click()
                for j,p in enumerate(g['photos']):
                    if j: q('.spf-next').click()
                    image=q('.spf-main-img')
                    image.evaluate('(e)=>e.decode()')
                    assert image.get_attribute('src')==p['image']
                    assert q('.spf-main-title').inner_text()==p['title']
                    assert q('.spf-counter').inner_text()==f'{j+1:02d} / {len(g["photos"]):02d}'
                    assert q('.spf-next').is_disabled()==(len(g['photos'])==1)
                    result = section.evaluate("""s=>{
                        const q=x=>s.querySelector(x),b=x=>q(x).getBoundingClientRect().toJSON(),
                        f=b('.spf-photo-frame'),m=b('.spf-meta'),c=b('.spf-counter'),n=b('.spf-inner-nav'),
                        t=b('.spf-label-title'),d=b('.spf-label-sub'),i=b('.spf-main-img'),
                        nav=b('.spf-nav'),sbox=s.getBoundingClientRect().toJSON();
                        const inside=(a,z)=>a.left>=z.left-1&&a.right<=z.right+1&&a.top>=z.top-1&&a.bottom<=z.bottom+1;
                        return {overlay:inside(m,f)&&inside(c,f)&&inside(n,f)&&inside(t,f)&&inside(d,f),
                        noCollision:c.bottom<=m.top+1, navBelow:nav.top>=f.bottom-1&&nav.bottom<=sbox.bottom+1,
                        noOverflow:s.scrollWidth<=s.clientWidth+1, fullFrame:inside(i,f)&&inside(f,i), fit:getComputedStyle(q('.spf-main-img')).objectFit,
                        gradient:getComputedStyle(q('.spf-photo-frame'),'::after').backgroundImage,
                        shadow:getComputedStyle(q('.spf-label-title')).textShadow,
                        font:getComputedStyle(q('.spf-label-title')).fontFamily,
                        arrowBackground:getComputedStyle(q('.spf-prev')).backgroundColor,
                        arrowLine:getComputedStyle(q('.spf-inner-nav')).borderBottomWidth,
                        photo:f,meta:m,counter:c,nav:nav,section:sbox};
                    }""")
                    assert result['overlay'], (width,height,g['name'],result)
                    assert result['noCollision'], (width,height,g['name'],result)
                    assert result['navBelow'] and result['noOverflow'], (width,height,g['name'],result)
                    assert result['fullFrame'] and result['fit']=='cover', (width,height,g['name'],result)
                    assert 'linear-gradient' in result['gradient'] and result['shadow']=='none',result
                    assert 'Forum' in result['font'] and result['arrowBackground']=='rgba(0, 0, 0, 0)' and result['arrowLine']=='1px',result
                if len(g['photos'])>1:
                    q('.spf-next').click()
                    assert q('.spf-counter').inner_text()==f'01 / {len(g["photos"]):02d}'
                    q('.spf-prev').click()
                    assert q('.spf-counter').inner_text()==f'{len(g["photos"]):02d} / {len(g["photos"]):02d}'
            q('.spf-tab').first.click()
            section.screenshot(path=str(OUT/f'etnika-space-{width}x{height}.png'))
            print(f'PASS {width}x{height}: 4 categories, all views, overlays and navigation',flush=True)
            page.close()
        browser.close()

if __name__=='__main__':
    groups=static_checks()
    print('PASS: 4 categories; 15 distinct photos; verified assets and equipment positions',flush=True)
    if '--render' in sys.argv: render_checks(groups)
