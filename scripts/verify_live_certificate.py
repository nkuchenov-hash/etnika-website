"""Browser acceptance checks for the published certificate preview."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

URL = "https://nkuchenov-hash.github.io/etnika-website/site/certificate.html"
REPORT = Path("reports/certificate")
REPORT.mkdir(parents=True, exist_ok=True)
results = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for width,height in [(390,844),(768,1024),(1024,768),(1536,900),(1920,1080),(2560,1440)]:
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1, is_mobile=width<761, has_touch=width<761)
        issues = []
        try:
            page.goto(URL, wait_until="domcontentloaded",timeout=60000)
            page.wait_for_selector("meta[name=etnika-certificate-source]",state="attached")
            page.evaluate("document.fonts.ready")
            sections = page.locator("main > section")
            if sections.count()!=7: issues.append(f"Unexpected section count: {sections.count()}")
            page.evaluate("""() => {document.querySelectorAll('main img').forEach(i=>i.loading='eager')}""")
            try:
                page.wait_for_function("""() => [...document.querySelectorAll('main img')].every(i=>i.complete)""",timeout=30000)
            except Exception:
                issues.append("Some images did not finish loading")
            broken=page.evaluate("""() => [...document.querySelectorAll('main img')].filter(i=>!i.complete||!i.naturalWidth).map(i=>i.src)""")
            if broken: issues.append({"broken_images":broken})
            geometry=page.evaluate("""() => ({
              overflow:document.documentElement.scrollWidth-innerWidth,
              copy:[...document.querySelectorAll('.hero-copy p,.studio-explanation p,.contact-copy p,.types-grid article>p')].map(e=>({text:e.textContent.slice(0,40),size:getComputedStyle(e).fontSize,weight:getComputedStyle(e).fontWeight,font:getComputedStyle(e).fontFamily})),
              galleryLayout:(()=>{const copy=document.querySelector('#certificate-gallery .gallery-copy'),view=document.querySelector('#certificate-gallery .gallery-view'),h=copy.querySelector('h2'),track=view.querySelector('.gallery-track'),c=copy.getBoundingClientRect(),v=view.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(h);const rects=[...range.getClientRects()];return {textOverflow:Math.max(0,...rects.map(r=>Math.max(r.right-c.right,c.left-r.left))),textOverPhoto:rects.some(r=>r.right>v.left+1&&r.left<v.right-1&&r.bottom>v.top+1&&r.top<v.bottom-1),scrollbar:getComputedStyle(track).scrollbarWidth,photoHeight:track.querySelector('button').getBoundingClientRect().height,photoWidth:track.querySelector('button').getBoundingClientRect().width};})(),
              croppedPhotos:[...document.querySelectorAll('#studio .studio-tile img,#certificate-gallery .gallery-track img,#certificate-included .included-grid img,#price .design-grid img,#certificate-plans .plan-photo>img:first-child,#certificate-types .type-image img')].filter(i=>{const f=getComputedStyle(i).objectFit;return f!=='contain'&&f!=='scale-down'}).map(i=>({src:i.src,fit:getComputedStyle(i).objectFit})),
              choice:{overlines:document.querySelectorAll('#price .cert-overline').length,steps:document.querySelectorAll('#price .step-head').length,topSections:document.querySelectorAll('main > #certificate-plans, main > #certificate-types').length},
              sharedComponents:{reviews:!!document.querySelector('#etnika-reviews .etnika-reviews-mount'),reviewDialog:!!document.getElementById('etnika-review-photo-dialog'),map:!!document.getElementById('etnika-contacts-map-live'),route:!!document.querySelector('#etnika-contacts-source .etnika-map-directions')},
              includedFraming:[...document.querySelectorAll('#certificate-included .included-photo')].map(p=>{const i=p.querySelector('img'),r=i.getBoundingClientRect(),native=i.naturalWidth/i.naturalHeight,actual=r.width/r.height;return {src:i.src,ratioError:Number.isFinite(native)?Math.abs(actual/native-1):null,width:r.width,height:r.height}}),
              includedRows:[...document.querySelectorAll('#certificate-included .included-row')].map(row=>{const photos=[...row.querySelectorAll('.included-photo')].map(p=>p.getBoundingClientRect());return {heights:photos.map(p=>p.height),gap:getComputedStyle(row).columnGap}}),
              heroLines:document.querySelectorAll('#certificate-hero .cert-overline').length,
              headerLinks:[...document.querySelectorAll('#etnika-site-header .esh__inner a')].filter(e=>e.getBoundingClientRect().width>0).map(e=>({label:e.textContent.trim()||e.getAttribute('aria-label'),left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right})),
              badAnchors:[...document.querySelectorAll('a[href^="#"]')].map(e=>e.getAttribute('href')).filter(h=>h.length>1&&!document.getElementById(h.slice(1))),
              photos:document.querySelectorAll('#gallery-track button').length,
              designs:document.querySelectorAll('.design-grid button').length,
              purchase:document.querySelectorAll('a[href="https://o7254.yclients.com/certificates"]').length,
              fonts:[document.fonts.check('400 40px Forum'),document.fonts.check('100 18px Geologica')]
            })""")
            if geometry["overflow"]>2: issues.append({"horizontal_overflow":geometry["overflow"]})
            gallery=geometry["galleryLayout"]
            if gallery["textOverflow"]>1 or gallery["textOverPhoto"]: issues.append({"gallery_title_overlap":gallery})
            if gallery["scrollbar"]!="none": issues.append("Native gallery scrollbar visible")
            if geometry["croppedPhotos"]: issues.append({"cropped_original_photos":geometry["croppedPhotos"]})
            if geometry["choice"]!={"overlines":1,"steps":3,"topSections":0}: issues.append({"choice_structure":geometry["choice"]})
            if not all(geometry["sharedComponents"].values()): issues.append({"missing_homepage_components":geometry["sharedComponents"]})
            if len(geometry["includedFraming"])!=6 or any(p["ratioError"] is None or p["ratioError"]>0.015 for p in geometry["includedFraming"]): issues.append({"benefits_photo_proportions":geometry["includedFraming"]})
            if width>760 and any(max(r["heights"])-min(r["heights"])>2 for r in geometry["includedRows"]): issues.append({"benefits_row_alignment":geometry["includedRows"]})
            if geometry["heroLines"]: issues.append("Unexpected hero overline")
            if geometry["badAnchors"]: issues.append({"bad_anchors":geometry["badAnchors"]})
            if geometry["photos"]!=27 or geometry["designs"]!=3 or geometry["purchase"]!=6: issues.append("Gallery/design/purchase count mismatch")
            if not all(geometry["fonts"]): issues.append("Fonts unavailable")
            for c in geometry["copy"]:
                if c["size"]!=("16px" if width<761 else "18px") or c["weight"]!="100" or "Geologica" not in c["font"]: issues.append({"body_typography":c})
            for a,b in zip(geometry["headerLinks"],geometry["headerLinks"][1:]):
                if a["right"]>b["left"]+1: issues.append({"header_overlap":[a,b]})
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
            for section in sections.all():
                name=section.get_attribute("id")
                section.scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                page.screenshot(path=str(REPORT/f"{name}-{width}.png"))
            results.append({"width":width,"height":height,"issues":issues,"geometry":geometry})
        except Exception as e:
            results.append({"width":width,"height":height,"issues":[repr(e),*issues]})
        finally:
            page.close()
    browser.close()
(REPORT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(results,ensure_ascii=False,indent=2))
assert all(not r["issues"] for r in results), "Certificate browser acceptance failed"
