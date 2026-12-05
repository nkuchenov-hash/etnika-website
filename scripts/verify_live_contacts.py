#!/usr/bin/env python3
"""Check real rendered CONTACTS spacing on the published ETNIKA site."""
from __future__ import annotations

import json
import os
from pathlib import Path
from playwright.sync_api import Error as PlaywrightError, sync_playwright

BASE = "https://nkuchenov-hash.github.io/etnika-website/site/"
SHA = os.environ.get("GITHUB_SHA", "manual")[:12]
OUT = Path("reports")
OUT.mkdir(exist_ok=True)
SIZES = [(1920, 1080), (1558, 886), (1440, 900), (1366, 768), (390, 844)]
MEASURE = r"""() => {
  const section = document.getElementById('etnika-contacts-source');
  const copy = section?.querySelector('.location-copy');
  const heading = section.querySelector('.location-map-heading');
  const address = copy.querySelector('.address');
  const routes = [...copy.querySelectorAll('p.etnika-route')];
  const grid = copy.querySelector('.contact-grid');
  const mapColumn = section.querySelector('.location-map-column');
  const location = section.querySelector('.location');
  const reviews = document.getElementById('etnika-reviews');
  const line = reviews?.querySelector('.etnika-editorial-top');
  const rect = e => e.getBoundingClientRect();
  const pc = getComputedStyle(copy);
  const header = document.querySelector('#etnika-site-header');
  const booking = copy.querySelector('.btn');
  const map = section.querySelector('.location-map');
  const pr = getComputedStyle(reviews);
  return {
    viewport: [innerWidth, innerHeight],
    sectionHeight: rect(section).height,
    availableHeight: innerHeight - rect(header).height,
    headerHeight: rect(header).height,
    headingY: rect(heading).top,
    bookingBottom: rect(booking).bottom,
    mapHeight: rect(map).height,
    sectionTop: rect(section).top,
    sectionBottom: rect(section).bottom,
    bodyFont: getComputedStyle(copy.querySelector('p.etnika-route')).fontSize,
    copyHeight: rect(copy).height,
    padTop: parseFloat(pc.paddingTop),
    padBottom: parseFloat(pc.paddingBottom),
    reviewsPadTop: parseFloat(pr.paddingTop),
    headingOffset: rect(heading).top - rect(mapColumn).top,
    headingAboveMap: rect(heading).bottom <= rect(map).top + 1,
    headingOutsideCopy: !copy.contains(heading),
    mapRatio: rect(mapColumn).width / rect(location).width,
    addressGap: rect(routes[0]).top - rect(address).bottom,
    routeGap: rect(routes[1]).top - rect(routes[0]).bottom,
    gridGap: rect(grid).top - rect(routes[routes.length-1]).bottom,
    buttonGap: rect(booking).top - rect(grid).bottom,
    lineHeight: parseFloat(getComputedStyle(routes[0]).lineHeight),
    reviewsLineOffset: line ? rect(line).top - rect(reviews).top : null,
    captionVisible: !!document.querySelector('.etnika-map-route-note'),
    directionsVisible: !!section.querySelector('.etnika-map-directions'),
    bodyOverflow: document.documentElement.scrollWidth > innerWidth + 2
  };
}"""

with sync_playwright() as pw:
    import shutil
    local_chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    browser = pw.chromium.launch(headless=True, **({"executable_path": local_chrome} if local_chrome else {}))
    for width, height in SIZES:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(os.environ.get("ETNIKA_TEST_URL", BASE) + f"?contacts-check={SHA}", wait_until="load", timeout=50000)
        page.locator("#etnika-contacts-source h2").wait_for(timeout=20000)
        # Some on-page navigation/redirect scripts can replace the document
        # just after DOMContentLoaded. Retry the *read-only* measurements.
        data = None
        for navigation_retry in range(8):
            try:
                page.evaluate("() => document.fonts.ready")
                page.evaluate("""() => {
                  const el=document.querySelector('#etnika-contacts-source');
                  const header=document.querySelector('#etnika-site-header');
                  window.scrollTo({top:el.getBoundingClientRect().top+scrollY-header.getBoundingClientRect().height,behavior:'instant'});
                }""")
                page.wait_for_timeout(500)
                data = page.evaluate(MEASURE)
                break
            except PlaywrightError as exc:
                if "Execution context was destroyed" not in str(exc):
                    raise
                page.wait_for_load_state("load", timeout=15000)
                page.wait_for_timeout(750)
        assert data is not None, "Published contacts geometry unavailable after page navigation retries"
        print("CONTACTS_GEOMETRY " + json.dumps(data, ensure_ascii=False), flush=True)
        assert not data["captionVisible"], ("Unrequested caption still present", data)
        assert data["directionsVisible"], ("Walking route link missing", data)
        assert not data["bodyOverflow"], ("Horizontal page overflow", data)
        assert abs(data["padTop"] - data["padBottom"]) <= 1, ("Asymmetric contacts padding", data)
        assert data["headingAboveMap"] and data["headingOutsideCopy"], ("Heading must be above the map", data)
        assert data["addressGap"] >= 23 and data["routeGap"] >= 15, ("Cramped route spacing", data)
        assert data["gridGap"] >= 23 and data["buttonGap"] >= 23, ("Cramped contact/CTA spacing", data)
        assert data["bookingBottom"] <= data["sectionBottom"] + 1, ("Booking button clipped", data)
        if width >= 1101:
            assert abs(data["mapRatio"] - .46) <= .005, ("Map must occupy 46 percent", data)
            assert abs(data["sectionHeight"] - data["copyHeight"]) <= 1.1, ("Unexpected section gap", data)
            assert data["bodyFont"] == "18px", ("Desktop body type changed", data)
            assert abs(data["lineHeight"] - 27.9) <= .3, ("Desktop body line-height changed", data)
        page.locator("#etnika-contacts-source").screenshot(path=str(OUT / f"etnika-live-contacts-{width}x{height}.png"), timeout=30000)
        page.close()
    browser.close()
print("Published contact block has equal standard top/bottom spacing, no extra caption.", flush=True)
