"""Restyle the actual Tilda certificate page without rebuilding its content."""
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup

SOURCE = "https://etnika-studio.ru/certificate"
PREVIEW = "https://nkuchenov-hash.github.io/etnika-website/site/"
dest = Path(sys.argv[1])
req = urllib.request.Request(SOURCE, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"})
with urllib.request.urlopen(req, timeout=45) as response:
    raw = response.read().decode("utf-8")
soup = BeautifulSoup(raw, "html.parser")
assert soup.head and soup.body and soup.select_one("#allrecords"), "Original Tilda document not retrieved"
source_text = " ".join(soup.stripped_strings)
for phrase in ("3000", "4500", "7000", "сертификат"):
    assert phrase.casefold() in source_text.casefold(), f"Original content missing: {phrase}"
purchase_links = [a for a in soup.select("a[href]") if "o7254.yclients.com" in a["href"]]
assert len(purchase_links) >= 5, "Purchase links missing from source"
# Retain the exact source records and the original media, including lazy-loaded media.
for element in soup.find_all(True):
    for attr in ("src", "href", "data-original", "data-src", "data-bg", "poster", "action"):
        value = element.get(attr)
        if isinstance(value, str) and value and not value.startswith(("#", "data:", "javascript:", "mailto:", "tel:", "blob:")):
            element[attr] = urljoin(SOURCE, value)
for tag in soup.select('meta[name="robots"], link[rel="canonical"]'):
    tag.decompose()
robots = soup.new_tag("meta", attrs={"name":"robots","content":"noindex, nofollow"})
soup.head.append(robots)
home = Path("site/index.html").read_text(encoding="utf-8")
hs = BeautifulSoup(home, "html.parser")
header = hs.select_one("#etnika-site-header")
assert header
header["data-hero"] = "false"
for a in header.select("a[href]"):
    href=a["href"]
    if href == "#etnika-gift":
        a["href"] = PREVIEW + "certificate.html"
        a["aria-current"] = "page"
    elif href == "#etnika-hero":
        a["href"] = PREVIEW
    elif href.startswith("#"):
        a["href"] = PREVIEW + href
for image in header.select("img[src]"):
    image["src"] = urljoin(PREVIEW, image["src"])
original_header=soup.select_one("#t-header")
assert original_header, "Cannot identify the original Tilda header; refusing to alter the page blindly"
# Hide only the shared Tilda header; leave all source records, links and scripts intact.
original_header["hidden"] = ""
original_header["style"] = original_header.get("style","") + ";display:none!important"
soup.body.insert(0, header)
for sid in ("etnika-header-design-system-20261105", "etnika-hero-footer-type-20261111", "etnika-header-transparent-20261124", "etnika-header-identity-20261124"):
    tag = hs.find("style", id=sid)
    assert tag, sid
    soup.head.append(tag)
style = soup.new_tag("style", id="etnika-certificate-style-only")
style.string = """
@font-face{font-family:Forum;src:url('assets/fonts/Forum-Regular.ttf') format('truetype');font-weight:400;font-display:swap}
@font-face{font-family:Geologica;src:url('assets/fonts/Geologica-VF.ttf') format('truetype');font-weight:100 900;font-display:swap}
:root{--etnika-font-display:Forum,Georgia,serif;--etnika-font-ui:Geologica,Arial,sans-serif;--etnika-body-size:18px;--et-u-edge:max(80px,calc((100vw - 1760px)/2));--red:#a9151d}
@media(max-width:1160px){:root{--et-u-edge:30px}}
@media(max-width:760px){:root{--et-u-edge:20px;--etnika-body-size:16px}}
/* No added hero lines, new photos, new blocks or substitute illustrations. */
#t-header{display:none!important}
#allrecords .etnika-copy,#allrecords .etnika-copy :is(span,b,strong,em){font-family:Geologica,Arial,sans-serif!important;font-weight:100!important}
#allrecords .etnika-heading,#allrecords .etnika-heading :is(span,b,strong,em){font-family:Forum,Georgia,serif!important;font-weight:400!important;letter-spacing:-.025em!important}
#allrecords .etnika-button,#allrecords .etnika-button :is(span,b,strong){font-family:Geologica,Arial,sans-serif!important;font-weight:300!important;border-radius:0!important}
#allrecords .etnika-copy.etnika-body{font-size:var(--etnika-body-size)!important;line-height:1.55!important}
#allrecords .etnika-copy.etnika-body :is(span,b,strong,em){font-size:inherit!important;line-height:inherit!important}
#allrecords .etnika-button{font-size:var(--etnika-body-size)!important}
"""
soup.head.append(style)
js = soup.new_tag("script", id="etnika-certificate-style-js")
js.string = """
(function(){
 const h=document.getElementById('etnika-site-header'),t=h.querySelector('.esh__toggle'),n=h.querySelector('.esh__mobile');
 function open(v){h.classList.toggle('is-open',v);t.setAttribute('aria-expanded',String(v));t.setAttribute('aria-label',v?'Закрыть меню':'Открыть меню');n.inert=!v}
 t.addEventListener('click',()=>open(!h.classList.contains('is-open')));
 n.addEventListener('click',e=>{if(e.target.closest('a'))open(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')open(false)});
 document.addEventListener('click',e=>{if(!h.contains(e.target))open(false)});
 function styleText(){
   document.querySelectorAll('#allrecords .tn-elem[data-elem-type="text"] .tn-atom, #allrecords .t-title, #allrecords .t-descr, #allrecords .t-text, #allrecords .tn-elem[data-elem-type="button"] .tn-atom, #allrecords .t-btn').forEach(el=>{
     if(el.closest('#t-header')||!el.textContent.trim())return;
     const c=getComputedStyle(el),fs=parseFloat(c.fontSize);
     if(!el.dataset.etnikaRole){
       const isButton=el.matches('.t-btn')||el.closest('[data-elem-type="button"]');
       el.dataset.etnikaRole=isButton?'button':(fs>=34||el.matches('.t-title')?'heading':'copy');
       if(!isButton&&fs>=12&&fs<34)el.dataset.etnikaBody='true';
     }
     el.classList.add('etnika-'+el.dataset.etnikaRole);
     if(el.dataset.etnikaBody==='true')el.classList.add('etnika-body');
   });
 }
 function start(){styleText();setTimeout(styleText,1000);setTimeout(styleText,2500)}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
 window.addEventListener('load',styleText);
})();
"""
soup.body.append(js)
# No content loss in the certificate's original body; only the shared menu is replaced visually.
assert len([a for a in soup.select("a[href]") if "o7254.yclients.com" in a["href"]]) == len(purchase_links)
output = str(soup)
assert "certificate-hero" not in output and "etnika-certificate-style-only" in output
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(output, encoding="utf-8")
print("Certificate source records:", len(soup.select(".t-rec")), "original purchase links:", len(purchase_links), "output bytes:", len(output.encode("utf-8")))
