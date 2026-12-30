"""Captures a fresh request template when Google Maps changes its format. For maintainers.

pip install playwright          (it uses the Chrome you already have)
python tools/refresh_pb.py

Opens one normal Maps search in Chrome, copies the `pb` parameter of the list request, removes the
session ids, and keeps it only if a real search works with it.
"""

import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from radar import gmaps  # noqa: E402

PAGE = "https://www.google.com/maps/search/pharmacy/@28.6315,77.2167,13z?hl=en"


def capture():
    seen = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1024, "height": 768})
        page.on("request", lambda r: "tbm=map" in r.url and seen.append(parse_qs(urlsplit(r.url).query).get("pb", [""])[0]))
        page.goto(PAGE, wait_until="domcontentloaded")
        for _ in range(12):                                      # scrolling the list asks for the next page
            page.wait_for_timeout(1000)
            if any("!7i20" in pb for pb in seen):
                break
            page.mouse.move(250, 500)
            page.mouse.wheel(0, 4000)
        browser.close()
    return next((pb for pb in seen if re.search(r"!1d[\d.]+!2d[\d.-]+!3d[\d.-]+", pb) and "!7i20" in pb), None)


def without_session(pb):
    """Every id that belongs to one browser session becomes 0. Google answers just the same."""
    return re.sub(r"(!\d+s|,p:)(?=[\w-]*\d)[\w-]{16,40}(?=[!:]|$)", r"\g<1>0", pb)


def main():
    fresh = capture()
    if not fresh:
        return "No list request seen. Open the page by hand and look for 'tbm=map' in the network tab."
    old = gmaps.TEMPLATE.read_text(encoding="ascii")
    gmaps.TEMPLATE.write_bytes(without_session(fresh).encode("ascii") + b"\n")
    try:
        assert gmaps.works(), "no list, or the same page twice"
    except Exception as e:
        gmaps.TEMPLATE.write_bytes(old.encode("ascii"))
        return f"The new template does not work ({e}); the old one is back. The reply itself may have changed: gmaps.parse_place."
    print("New template saved and tested.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
