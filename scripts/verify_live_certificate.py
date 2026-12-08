"""Browser acceptance checks for the published certificate preview."""
from pathlib import Path
import json
import os
from playwright.sync_api import sync_playwright

BASE = "https://nkuchenov-hash.github.io/etnika-website/site/"
BUILD = os.getenv("GITHUB_SHA","manual")
URL = BASE + "certificate.html?build=" + BUILD
REPORT = Path("reports/certificate")
REPORT.mkdir(parents=True, exist_ok=True)
results = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for width,height in [(375,667),(390,844),(768,1024),(1024,768),(1366,768),(1536,900),(1920,1080),(2560,1440)]:
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1, is_mobile=width<761, has_touch=width<761)
        issues = []
        try:
            page.goto(URL, wait_until="domcontentloaded",timeout=60000)
            page.wait_for_selector("meta[name=etnika-certificate-build][content='20261207-v12-carousel']",state="attached")
            page.evaluate("document.fonts.ready")
            sections = page.locator("main > section")
            if sections.count()!=7: issues.append(f"Unexpected section count: {sections.count()}")
            page.evaluate("""() => {document.querySelectorAll('main > section:not(#etnika-reviews):not(#etnika-contacts-source) img').forEach(i=>i.loading='eager')}""")
            try:
                page.wait_for_function("""() => [...document.querySelectorAll('main > section:not(#etnika-reviews):not(#etnika-contacts-source) img')].every(i=>i.complete)""",timeout=30000)
            except Exception:
                issues.append("Some images did not finish loading")
            broken=page.evaluate("""() => [...document.querySelectorAll('main > section:not(#etnika-reviews):not(#etnika-contacts-source) img')].filter(i=>!i.complete||!i.naturalWidth).map(i=>i.src)""")
            if broken: issues.append({"broken_images":broken})
            geometry=page.evaluate("""() => ({
              overflow:document.documentElement.scrollWidth-innerWidth,
              copy:[...document.querySelectorAll('.hero-copy p,.studio-explanation p,.contact-copy p,.types-grid article>p')].map(e=>({text:e.textContent.slice(0,40),size:getComputedStyle(e).fontSize,weight:getComputedStyle(e).fontWeight,font:getComputedStyle(e).fontFamily})),
              galleryLayout:(()=>{const copy=document.querySelector('#certificate-gallery .gallery-copy'),view=document.querySelector('#certificate-gallery .gallery-view'),h=copy.querySelector('h2'),track=view.querySelector('.gallery-track'),c=copy.getBoundingClientRect(),v=view.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(h);const rects=[...range.getClientRects()];return {textOverflow:Math.max(0,...rects.map(r=>Math.max(r.right-c.right,c.left-r.left))),textOverPhoto:rects.some(r=>r.right>v.left+1&&r.left<v.right-1&&r.bottom>v.top+1&&r.top<v.bottom-1),scrollbar:getComputedStyle(track).scrollbarWidth,photoHeight:track.querySelector('button').getBoundingClientRect().height,photoWidth:track.querySelector('button').getBoundingClientRect().width};})(),
              framing:[...document.querySelectorAll('#studio .studio-tile img,#certificate-gallery .gallery-track img,#certificate-plans .plan-photo>img:first-child')].filter(i=>getComputedStyle(i).objectFit!=='cover').map(i=>({src:i.src,fit:getComputedStyle(i).objectFit})),
              heroPhoto:(()=>{const root=document.querySelector('#certificate-hero'),art=root.querySelector('.certificate-hero-art.is-active img'),r=art.getBoundingClientRect(),box=root.getBoundingClientRect(),copy=root.querySelector('.hero-copy'),cr=copy.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(copy.querySelector('h1'));const textRects=[...range.getClientRects()].filter(t=>t.width>0);return {count:root.querySelectorAll('[data-hero-slide]').length,active:root.querySelectorAll('.certificate-hero-art.is-active').length,fit:getComputedStyle(art).objectFit,filter:getComputedStyle(art).filter,heightError:Math.abs(r.height-box.height),viewportError:Math.abs(box.height-(window.innerHeight-document.querySelector("#etnika-site-header").getBoundingClientRect().height)),bottomError:Math.abs(box.bottom+window.scrollY-window.innerHeight),widthError:Math.abs(r.width-box.width),copyOverflow:Math.max(0,...textRects.map(t=>t.right-cr.right)),copyBottom:cr.bottom-box.bottom,photoReady:art.complete&&art.naturalWidth>0}})(),
              choice:{overlines:document.querySelectorAll('#price .cert-overline').length,steps:document.querySelectorAll('#price .step-head').length,topSections:document.querySelectorAll('main > #certificate-plans, main > #certificate-types').length},
              sharedComponents:{reviews:!!document.querySelector('#etnika-reviews .etnika-reviews-mount,#etnika-reviews .urw,#etnika-reviews [data-reviews-project]'),reviewDialog:!!document.getElementById('etnika-review-photo-dialog'),map:!!document.getElementById('etnika-contacts-map-live'),route:!!document.querySelector('#etnika-contacts-source .etnika-map-directions')},
              includedFraming:[...document.querySelectorAll('#certificate-included .included-grid figure img')].map(i=>{const r=i.getBoundingClientRect();return {src:i.src,fit:getComputedStyle(i).objectFit,width:r.width,height:r.height}}),
              heroLines:document.querySelectorAll('#certificate-hero .cert-overline').length,
              headerLinks:[...document.querySelectorAll('#etnika-site-header .esh__inner a')].filter(e=>e.getBoundingClientRect().width>0).map(e=>({label:e.textContent.trim()||e.getAttribute('aria-label'),left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right})),
              badAnchors:[...document.querySelectorAll('a[href^="#"]')].map(e=>e.getAttribute('href')).filter(h=>h.length>1&&!document.getElementById(h.slice(1))),
              photos:document.querySelectorAll('#gallery-track button').length,
              designs:document.querySelectorAll('.design-grid button').length,
              purchase:document.querySelectorAll('a[href="https://o7254.yclients.ru/certificates"]').length,
              fonts:[document.fonts.check('400 40px Forum'),document.fonts.check('100 18px Geologica')]
            })""")
            if geometry["overflow"]>2: issues.append({"horizontal_overflow":geometry["overflow"]})
            gallery=geometry["galleryLayout"]
            if gallery["textOverflow"]>1 or gallery["textOverPhoto"]: issues.append({"gallery_title_overlap":gallery})
            if gallery["scrollbar"]!="none": issues.append("Native gallery scrollbar visible")
            if geometry["framing"]: issues.append({"original_mosaic_framing_changed":geometry["framing"]})
            hero=geometry["heroPhoto"]
            if hero["count"]!=3 or hero["active"]!=1 or hero["fit"]!="cover" or hero["filter"]!="none" or hero["heightError"]>2 or hero["viewportError"]>2 or hero["bottomError"]>2 or hero["widthError"]>2 or hero["copyOverflow"]>2 or hero["copyBottom"]>2 or not hero["photoReady"]: issues.append({"hero_photo_composition":hero})
            if geometry["choice"]!={"overlines":1,"steps":3,"topSections":0}: issues.append({"choice_structure":geometry["choice"]})
            if not all(v for k,v in geometry["sharedComponents"].items() if k!="reviews"): issues.append({"missing_homepage_components":geometry["sharedComponents"]})
            try:
                page.wait_for_selector("#etnika-reviews .urw,#etnika-reviews [data-reviews-project]",state="attached",timeout=12000)
            except Exception:
                issues.append("Reviews widget not confirmed")
            if len(geometry["includedFraming"])!=6 or any(p["fit"]!=("contain" if j==0 else "cover") or p["width"]<=0 or p["height"]<=0 for j,p in enumerate(geometry["includedFraming"])): issues.append({"benefits_photo_framing":geometry["includedFraming"]})
            if len(geometry["includedFraming"])==6 and any(max(p[k] for p in geometry["includedFraming"])-min(p[k] for p in geometry["includedFraming"])>2 for k in ("width","height")): issues.append({"unequal_benefits_cells":geometry["includedFraming"]})
            if geometry["heroLines"]: issues.append("Unexpected hero overline")
            if geometry["badAnchors"]: issues.append({"bad_anchors":geometry["badAnchors"]})
            if geometry["photos"]!=27 or geometry["designs"]!=3 or geometry["purchase"]!=5: issues.append("Gallery/design/purchase count mismatch")
            if not all(geometry["fonts"]): issues.append("Fonts unavailable")
            for c in geometry["copy"]:
                if c["size"]!=("16px" if width<761 else "18px") or c["weight"]!="100" or "Geologica" not in c["font"]: issues.append({"body_typography":c})
            for a,b in zip(geometry["headerLinks"],geometry["headerLinks"][1:]):
                if a["right"]>b["left"]+1: issues.append({"header_overlap":[a,b]})
            page.locator("#certificate-hero [data-hero-play]").click() if page.locator("#certificate-hero [data-hero-play]").get_attribute("aria-pressed")=="false" else None
            for n in range(3):
                page.locator(f"#certificate-hero [data-hero-go='{n}']").click()
                page.wait_for_timeout(600)
                if page.locator("#certificate-hero").get_attribute("data-hero-index")!=str(n): issues.append(f"Hero slide {n} did not activate")
                if page.locator("#certificate-hero .certificate-hero-art.is-active").count()!=1: issues.append("Hero active slide count mismatch")
                page.locator("#certificate-hero").screenshot(path=str(REPORT/f"hero-{width}-slide-{n+1}.png"))
            page.locator("#certificate-hero [data-hero-next]").click()
            if page.locator("#certificate-hero").get_attribute("data-hero-index")!="0": issues.append("Hero next wrap failed")
            page.locator("#certificate-hero [data-hero-prev]").click()
            if page.locator("#certificate-hero").get_attribute("data-hero-index")!="2": issues.append("Hero previous wrap failed")
            page.locator("#certificate-hero [data-hero-go='0']").click()
            page.wait_for_timeout(600)
            page.screenshot(path=str(REPORT/f"hero-{width}.png"))
            if width<761:
                page.locator(".esh__toggle").click()
                if page.locator(".esh__toggle").get_attribute("aria-expanded")!="true": issues.append("Mobile menu did not open")
                page.keyboard.press("Escape")
                if page.locator(".esh__toggle").get_attribute("aria-expanded")!="false": issues.append("Mobile menu did not close")
            page.locator("#gallery-track button").first.click()
            if not page.locator("#certificate-lightbox").evaluate("(e)=>e.open"): issues.append("Gallery lightbox failed")
            page.locator("#certificate-lightbox [data-next]").click()
            if not page.locator("#certificate-lightbox [data-count]").inner_text().startswith("2 /"): issues.append("Gallery next failed")
            page.keyboard.press("Escape")
            page.locator(".design-grid button").first.click()
            if not page.locator("#certificate-lightbox").evaluate("(e)=>e.open"): issues.append("Certificate design preview failed")
            page.keyboard.press("Escape")
            # Compare the shared sections to the current homepage at the same viewport.
            def shared_geometry(tab):
                return tab.evaluate("""() => {
                    const selectors=['#etnika-reviews','.etnika-reviews-overline','.etnika-reviews-heading'];
                    return Object.fromEntries(selectors.map(s=>{const e=document.querySelector(s);if(!e)throw new Error('Missing shared component: '+s);const c=getComputedStyle(e),r=e.getBoundingClientRect();return [s,{width:r.width,fontSize:c.fontSize,fontFamily:c.fontFamily,lineHeight:c.lineHeight,paddingTop:c.paddingTop,paddingBottom:c.paddingBottom,background:c.backgroundColor}]}))
                }""")
            home=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1,is_mobile=width<761,has_touch=width<761)
            try:
                home.goto(BASE+"?build="+BUILD,wait_until="domcontentloaded",timeout=60000)
                home.locator("#etnika-contacts-source").wait_for(state="attached",timeout=20000)
                home.evaluate("document.fonts.ready")
                reference=shared_geometry(home)
                actual=shared_geometry(page)
                differences=[]
                for selector, props in reference.items():
                    for prop, expected in props.items():
                        observed=actual[selector][prop]
                        if prop=="width":
                            if abs(expected-observed)>2: differences.append([selector,prop,expected,observed])
                        elif expected!=observed:
                            differences.append([selector,prop,expected,observed])
                if differences: issues.append({"shared_section_differences":differences})
                home.locator("#etnika-contacts-source").screenshot(path=str(REPORT/f"homepage-contacts-{width}.png"),timeout=30000)
            finally:
                home.close()
            page.locator("#etnika-contacts-source").scroll_into_view_if_needed()
            try:
                page.wait_for_function("""() => ['ready','fallback'].includes(document.querySelector('#etnika-contacts-source .location-map').dataset.mapState)""",timeout=22000)
            except Exception:
                issues.append("Contact map did not finish initialization")
            map_state=page.evaluate("""() => {const root=document.getElementById('etnika-contacts-map-live'),shell=root.closest('.location-map');return {state:shell.dataset.mapState||'unknown',canvas:(function count(node){let n=0;for(const e of node.querySelectorAll('*')){if(e.matches('canvas')&&e.getBoundingClientRect().width>0&&e.getBoundingClientRect().height>0)n++;if(e.shadowRoot)n+=count(e.shadowRoot)}return n})(root),markers:root.querySelectorAll('.etnika-map-studio,.etnika-map-exit,.etnika-map-station').length}}""")
            if map_state["state"]!="ready" or map_state["canvas"]<1 or map_state["markers"]<3: issues.append({"interactive_map_not_confirmed":map_state})
            geometry["map"]=map_state
            contact_layout=page.evaluate("""() => {const root=document.querySelector('#etnika-contacts-source'),map=root.querySelector('.location-map'),copy=root.querySelector('.location-copy'),heading=copy.querySelector('h2.etnika-section-heading'),a=map.getBoundingClientRect(),b=copy.getBoundingClientRect();return {heading:!!heading,obsoleteHeading:!!root.querySelector('.location-map-heading'),ratio:a.width/(a.width+b.width),heightDelta:Math.abs(a.height-b.height),mapLeft:a.left< b.left,overflow:root.scrollWidth-root.clientWidth}}""")
            if not contact_layout["heading"] or contact_layout["obsoleteHeading"] or contact_layout["overflow"]>2: issues.append({"contacts_layout":contact_layout})
            if width>1100 and (abs(contact_layout["ratio"]-.46)>.015 or contact_layout["heightDelta"]>2 or not contact_layout["mapLeft"]): issues.append({"contacts_desktop_geometry":contact_layout})
            for section in sections.all():
                name=section.get_attribute("id")
                section.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                section.screenshot(path=str(REPORT/f"{name}-{width}.png"),timeout=30000)
            results.append({"width":width,"height":height,"issues":issues,"geometry":geometry})
        except Exception as e:
            results.append({"width":width,"height":height,"issues":[repr(e),*issues]})
        finally:
            page.close()
    browser.close()
(REPORT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(results,ensure_ascii=False,indent=2))
assert all(not r["issues"] for r in results), "Certificate browser acceptance failed"
