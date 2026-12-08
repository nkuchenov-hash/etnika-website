"""Computed typography audit for the two working ETNIKA pages; no draft pages."""
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT=Path("reports/site-typography")
OUT.mkdir(parents=True,exist_ok=True)
BASE="https://nkuchenov-hash.github.io/etnika-website/site/"
SHA=os.environ.get("GITHUB_SHA","manual")
CHECKS={
 "home": [
 ("#etnika-block-02-final .etnika-b02__description","body"),
 ("#etnika-process-interactive .p27-sub,#etnika-process-interactive .p27-desc","body"),
 ("#etnika-faq .faq-answer p,#etnika-faq-tariffs .faq-answer p,.faq-side-note","body"),
 ("#etnika-gift .eg-sub,#etnika-gift .eg-note","body"),
 ("#etnika-special-sets .ss-caption,#etnika-special-sets .ss-features li","body"),
 ("#etnika-special-sets .ss-book,#etnika-gift .eg-cta","ui"),
 ("h2.etnika-section-heading","display"),
 ("#etnika-tariff-host .order-summary,#etnika-tariff-host .duration .capacity,#etnika-tariff-host .tariff-duration-ideas,#etnika-tariff-host .tariff-base-included li","body"),
 ("#etnika-tariff-host .mode,#etnika-tariff-host #book,#etnika-tariff-host .bg-selection-name,#etnika-tariff-host .set-full summary","ui"),
 ],
 "certificate":[
 ("#certificate-hero h1,#studio .cert-heading,#certificate-gallery h2,#certificate-included .cert-heading,#price .cert-heading","display"),
 ("#certificate-hero .hero-copy p,#certificate-hero .hero-price small,#studio figcaption,#studio .studio-explanation p,#certificate-included figcaption,#price .plan-price small,#price .plan-grid article p,#price .types-grid article p,#price .condition","body"),
 (".cert-cta,.counter","ui"),
 ],
}
COMMON=[
 ("#etnika-site-header .esh__nav a,#etnika-site-header .esh__booking,#etnika-site-header .esh__phone,#etnika-contacts-source .contact-grid small,#etnika-contacts-source .btn,#etnika-contacts-source .etnika-map-directions,#etnika-site-footer .etf-column a","ui"),
 ("#etnika-contacts-source .location-copy p,#etnika-contacts-source .contact-grid a,#etnika-contacts-source .contact-grid span,#etnika-site-footer .etf-column p,#etnika-site-footer .etf-column address","body"),
]
METRICS="""e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return {text:e.textContent.trim().slice(0,100),size:parseFloat(s.fontSize),weight:s.fontWeight,font:s.fontFamily,line:parseFloat(s.lineHeight),transform:s.textTransform,width:r.width,height:r.height,visibility:s.visibility}}"""
results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch()
 for name,url in [("home","index.html"),("certificate","certificate.html")]:
  for w,h in [(1920,1080),(1662,896),(1366,768),(1024,768),(390,844),(375,667)]:
   page=browser.new_page(viewport={"width":w,"height":h},device_scale_factor=1)
   errors=[];samples=[]
   try:
    page.goto(BASE+url+"?typography="+SHA,wait_until="domcontentloaded",timeout=60000)
    page.locator('link[href*="etnika-body-type.css?v=20261208-site-audit"]').wait_for(state="attached")
    page.evaluate("document.fonts.ready")
    if not page.evaluate("document.fonts.check('400 40px Forum') && document.fonts.check('100 18px Geologica')"): errors.append("Font loading failed")
    for selector,role in CHECKS[name]+COMMON:
     for node in page.locator(selector).all():
      if not node.is_visible(): continue
      m=node.evaluate(METRICS)
      if not m["text"] or m["visibility"]!="visible": continue
      samples.append({"role":role,**m})
      min_size=18 if w>=1920 else 16
      body_size=18 if w>=761 else 16
      bad=(role=="body" and (abs(m["size"]-body_size)>.1 or m["weight"]!="100" or "Geologica" not in m["font"] or abs(m["line"]/m["size"]-1.55)>.02)) or (role=="ui" and m["size"]<min_size-.1) or (role=="display" and ("Forum" not in m["font"] or m["weight"]!="400" or m["transform"]!="uppercase"))
      if bad: errors.append({"role":role,**m})
    if page.evaluate("document.documentElement.scrollWidth>innerWidth+2"): errors.append("Horizontal overflow")
    if name=="certificate":
     for n in range(3):
      page.locator(f'#certificate-hero [data-hero-go="{n}"]').click()
      page.wait_for_timeout(600)
      page.locator("#certificate-hero").screenshot(path=str(OUT/f"{name}-{w}-hero-{n+1}.png"))
     page.locator("#certificate-gallery").screenshot(path=str(OUT/f"{name}-{w}-gallery.png"))
    else:
     page.locator("#etnika-block-02-final").screenshot(path=str(OUT/f"{name}-{w}-about.png"))
     page.locator("#etnika-tariff-host").screenshot(path=str(OUT/f"{name}-{w}-tariff.png"))
    page.locator("#etnika-contacts-source").screenshot(path=str(OUT/f"{name}-{w}-contacts.png"))
   except Exception as e: errors.append(str(e))
   finally:
    results.append({"page":name,"width":w,"height":h,"errors":errors,"samples":samples})
    print(name,w,"PASS" if not errors else json.dumps(errors,ensure_ascii=False),flush=True)
    page.close()
 browser.close()
(OUT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
assert all(not x["errors"] for x in results),"Typography audit found defects"
