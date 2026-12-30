"""Turns one shop's details into its website and its counter poster. Plain files, no server needed."""

import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlsplit

from . import phones, qr

TEMPLATES = Path(__file__).with_name("templates")
THEMES = {"hara": "#0b6a48", "neela": "#14469c", "laal": "#a81f2d", "jamuni": "#4c2f85"}
MONTHS_HI = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
MONTHS_EN = "January February March April May June July August September October November December".split()
ICONS = {
    "call": '<path d="M6.6 3h3l1.5 4.6-2.2 1.7a12.6 12.6 0 0 0 5.8 5.8l1.7-2.2L21 14.4v3a3 3 0 0 1-3.3 3A16.6 '
            '16.6 0 0 1 3.6 6.3 3 3 0 0 1 6.6 3z"/>',
    "chat": '<path d="M12 3.5a8.5 8.5 0 0 0-7.3 12.8L3.6 20.4l4.2-1.1A8.5 8.5 0 1 0 12 3.5z"/>',
    "way": '<path d="M12 21s-7-6.1-7-11.2a7 7 0 1 1 14 0C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.4"/>',
}


def fill(template, values):
    page = (TEMPLATES / template).read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m.group(1)]), page)


def slug(text):
    """A name that works in a web address: 'Gupta Medical, Rampur' -> 'gupta-medical-rampur'."""
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:50].strip("-")


def day(iso, language="en"):
    d = date.fromisoformat(iso)
    return f"{d.day} {(MONTHS_HI if language == 'hi' else MONTHS_EN)[d.month - 1]} {d.year}"


def web_address(url):
    """https://... with nothing risky in it, or ''."""
    url = (url or "").strip()
    if not url:
        return ""
    url = url if re.match(r"https?://", url, re.I) else "https://" + url
    host = urlsplit(url).hostname or ""
    return url.rstrip("/") if "." in host and not re.search(r"[\s\"'<>\\]", url) else ""


# ------------------------------------------------------------------ the order's checklist


def checklist(shop, stock, has_photo):
    """What FSDA UP's order of 1 October 2026 asks for, and whether this shop has it.

    [(point of the order, what it is, done?)] in the order's own sequence.
    """
    person = shop.get("pharmacist") or {}
    points = [
        ("1", "Pharmacy ka naam", bool(shop.get("name"))),
        ("1", "Licence sankhya", bool(shop.get("licences"))),
        ("1", "Licence dharak ka naam", bool(shop.get("holder"))),
        ("1", "Licensed premises ka pata", bool(shop.get("address"))),
        ("1", "Pharmacist ka naam", bool(person.get("name"))),
        ("1", "Pharmacist registration number", bool(person.get("reg_no"))),
        ("1", "Pharmacist ki photo", bool(has_photo)),
        ("1", "Stock (har hafte)", bool(stock and stock["items"])),
    ]
    if shop.get("type") == "hospital":
        items = (stock or {}).get("items") or []
        full = [i for i in items if all(i.get(f) for f in ("maker", "brand", "generic", "ptr", "ptc"))]
        points.append(("3", "Price list: company, brand, generic, PTR, PTC", bool(items) and len(full) == len(items)))
    points.append(("4", "Website ka pata aur QR counter par", bool(web_address(shop.get("url")))))
    return points


# ------------------------------------------------------------------ pages


def _pair(hindi, english):
    return f'<span class="hi">{hindi}</span><span class="en">{english}</span>'


def _button(icon, href, hindi, english):
    return (f'<a href="{html.escape(href)}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.9" stroke-linejoin="round" aria-hidden="true">{ICONS[icon]}</svg>'
            f'{_pair(hindi, english)}</a>')


def _map_link(shop):
    if shop.get("lat") and shop.get("lng"):
        return f"https://www.google.com/maps/search/?api=1&query={shop['lat']},{shop['lng']}"
    return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{shop['name']} {shop.get('address', '')}")


def page(shop, stock, photo=None):
    """The website: one HTML file. `photo` is the file name next to it, or None."""
    e = {k: html.escape(str(v)) for k, v in shop.items() if isinstance(v, (str, int, float))}
    person = shop.get("pharmacist") or {}
    theme = shop.get("theme") if shop.get("theme") in THEMES else "hara"
    updated = shop.get("stock_on") or date.today().isoformat()
    items, columns = (stock or {}).get("items") or [], (stock or {}).get("columns") or []

    show = [f for f in ("qty", "mrp", "ptr", "ptc") if f in columns]
    if shop.get("type") == "hospital":                  # the order's format: ..., PTR, PTC. Stock comes after.
        show = [f for f in ("ptr", "ptc", "mrp", "qty") if f in columns]
    if shop.get("hide_mrp"):
        show = [f for f in show if f != "mrp"]
    if shop.get("type") != "hospital":                  # what the shop paid is nobody else's business
        show = [f for f in show if f != "ptr"]
    if not show and items:
        show = ["qty"]
    exact = "qty" in columns and not shop.get("hide_qty")
    keep = {"brand", "generic", "maker", "pack", *show} - (set() if exact else {"qty"})
    data = {"show": show, "exact": exact, "full": shop.get("type") == "hospital",
            "items": [{k: v for k, v in i.items() if k in keep} for i in items]}

    reach, number = [], shop.get("phone")
    if number:
        reach.append(_button("call", "tel:" + phones.dial(number), "फ़ोन करें", "Call"))
    if phones.whatsapp(shop.get("whatsapp") or number):
        reach.append(_button("chat", "https://wa.me/" + phones.whatsapp(shop.get("whatsapp") or number),
                             "WhatsApp", "WhatsApp"))
    reach.append(_button("way", _map_link(shop), "रास्ता", "Directions"))

    visit = [f"<p><b>{_pair('पता', 'Address')}</b>{e.get('address', '')}</p>"]
    if shop.get("hours"):
        visit.append(f"<p><b>{_pair('समय', 'Hours')}</b>{e['hours']}</p>")
    if number:
        visit.append(f"<p><b>{_pair('फ़ोन', 'Phone')}</b>{html.escape(phones.show(number))}</p>")

    ld = {"@context": "https://schema.org", "@type": "Pharmacy", "name": shop.get("name"),
          "address": shop.get("address"), "telephone": phones.dial(number) if number else None}
    return fill("shop.html", {
        "theme": theme, "board": THEMES[theme], "board_hex": THEMES[theme][1:],
        "cross": "#c62828" if theme != "laal" else THEMES["laal"],
        "name": e.get("name", ""), "also": f'<p class="also">{e["name_hi"]}</p>' if shop.get("name_hi") else "",
        "city_title": f", {e['city']}" if shop.get("city") else "",
        "sample": ('<p class="sample">' + _pair("नमूना वेबसाइट। यह असली दुकान नहीं है।",
                                               "Sample website. This is not a real shop.") + "</p>") if shop.get("sample") else "",
        "dl": f'<p class="dl">D.L. No. {e["licences"]}</p>' if shop.get("licences") else "",
        "address": e.get("address", ""), "licences": e.get("licences", ""), "holder": e.get("holder", ""),
        "pharmacist": html.escape(person.get("name") or ""), "reg_no": html.escape(person.get("reg_no") or ""),
        "photo": (f'<img src="{html.escape(photo)}" alt="{html.escape(person.get("name") or "Pharmacist")}" '
                  'width="112" height="138">' if photo else ""),
        "on_board": (f'<a href="#licence">{_pair("फार्मासिस्ट", "Pharmacist")}: {html.escape(person["name"])}</a>'
                     if person.get("name") else ""),
        "reach": "".join(reach), "visit": "".join(visit), "date_en": day(updated),
        "when": (_pair(f"{len(items):,} दवाइयाँ। स्टॉक {day(updated, 'hi')} को अपडेट हुआ।",
                       f"{len(items):,} medicines. Stock updated on {day(updated)}.") if items else
                 _pair("दवाओं की सूची जल्दी ही यहाँ आएगी। अभी दुकान पर फ़ोन करके पूछ लें।",
                       "The medicine list will be here soon. For now, please call the store.")),
        "ld": _json({k: v for k, v in ld.items() if v}), "data": _json(data),
    })


def _json(value):
    """JSON that cannot close the <script> tag it sits in."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def poster(shop):
    """One A4 sheet for the counter: the shop's board, the QR and the address in big letters."""
    url = web_address(shop.get("url"))
    if not url:
        raise ValueError("Pehle website live karo, phir uska pata yahan likho. QR usi pate ka banega.")
    shown = re.sub(r"^https?://", "", url)
    theme = shop.get("theme") if shop.get("theme") in THEMES else "hara"
    name = shop.get("name") or ""
    hospital = shop.get("type") == "hospital"
    return fill("poster.html", {
        "theme": theme, "board": THEMES[theme], "name": html.escape(name),
        "name_mm": 19 if len(name) <= 18 else 15 if len(name) <= 28 else 11.5,
        "also": f'<p class="also">{html.escape(shop["name_hi"])}</p>' if shop.get("name_hi") else "",
        "licences": html.escape(shop.get("licences") or ""), "qr": qr.svg(url, "Website ka QR code"),
        "url_shown": html.escape(shown), "url_mm": 10 if len(shown) <= 26 else 7.6 if len(shown) <= 36 else 6,
        "what": ("दवाओं की खरीद दर (PTR) और मरीज़ का दाम (PTC), फार्मासिस्ट का नाम, स्टॉक हर हफ़्ते अपडेट" if hospital
                 else "फार्मासिस्ट का नाम, रजिस्ट्रेशन, लाइसेंस और दवाओं का स्टॉक, हर हफ़्ते अपडेट"),
    })
