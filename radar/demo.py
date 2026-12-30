"""A made-up town for trying the app, for the screenshots and for the tests. No real shop is in it."""

import random
from pathlib import Path

from . import geo

SAMPLE = Path(__file__).resolve().parent.parent / "sample"

CENTRE = {"label": "Namuna Nagar (demo)", "lat": 26.4499, "lng": 80.3319, "rough": False}
FIRST = ("Namuna", "Udaharan", "Kalpanik", "Nakli", "Demo", "Sample", "Misaal", "Banawati")
LAST = {"medical": ("Medical Store", "Medicos", "Pharmacy", "Medical Hall", "Chemist"),
        "hospital": ("Hospital", "Nursing Home")}
CATEGORY = {"medical": "Pharmacy", "hospital": "Hospital"}


def town(count=230, seed=7):
    dice = random.Random(seed)
    markets = [(dice.uniform(-2.2, 2.2), dice.uniform(-2.2, 2.2), dice.uniform(0.25, 0.7)) for _ in range(6)]
    markets.append((0.0, 0.0, 0.5))
    shops = []
    for n in range(count):
        kind = "hospital" if dice.random() < 0.2 else "medical"
        east, north, spread = dice.choice(markets)
        lat, lng = geo.shift(CENTRE["lat"], CENTRE["lng"], dice.gauss(east, spread), dice.gauss(north, spread))
        luck = dice.random()
        site = ("https://example.com" if luck < 0.05 else "https://instagram.com/example" if luck < 0.12 else None)
        shops.append({
            "id": f"demo-{n}", "name": f"{dice.choice(FIRST)} {dice.choice(LAST[kind])} {n + 1}",
            "address": f"Ward {dice.randint(1, 24)}, Namuna Nagar, Uttar Pradesh", "area": f"Ward {dice.randint(1, 24)}",
            "lat": lat, "lng": lng, "phone": f"+9100000{n:05d}" if dice.random() < 0.7 else None,
            "website": site, "whatsapp": None, "rating": round(dice.uniform(3.2, 5), 1),
            "reviews": int(dice.expovariate(1 / 40)), "categories": [CATEGORY[kind]], "source": "demo"})
    return shops


def make_search(shops=None):
    """Behaves like Google Maps: nearest 20 per page, for the words you asked."""
    shops = shops or town()

    def search(query, lat, lng, span_m, offset=0):
        kind = "hospital" if "hospital" in query or "nursing" in query else "medical"
        near = sorted((s for s in shops if s["categories"] == [CATEGORY[kind]]),
                      key=lambda s: geo.km(lat, lng, s["lat"], s["lng"]))
        reach = max(span_m / 1000 * 1.5, 0.8)
        near = [s for s in near if geo.km(lat, lng, s["lat"], s["lng"]) <= reach]
        return [dict(s) for s in near[offset:offset + 20]]
    return search


CLIENT = {
    "name": "Namuna Medical Store", "name_hi": "नमूना मेडिकल स्टोर", "type": "retail", "theme": "hara",
    "address": "Shop 4, Udaharan Market, Namuna Nagar, Uttar Pradesh 000000", "city": "Namuna Nagar",
    "phone": "0000000000", "hours": "Subah 8 se raat 11, roz", "licences": "UP00200000000, UP00210000000",
    "holder": "Udaharan Kumar", "sample": True, "stock_file": "stock.csv", "pharmacist": {"name": "Kalpana Udaharan", "reg_no": "UP-000000"},
}
HOSPITAL = {
    **CLIENT, "name": "Udaharan Hospital Pharmacy", "name_hi": "उदाहरण हॉस्पिटल फार्मेसी", "type": "hospital",
    "theme": "neela", "stock_file": "hospital-price-list.csv", "address": "Ground floor, Udaharan Hospital, Namuna Nagar, Uttar Pradesh 000000",
}


def fill(book, which=(CLIENT, HOSPITAL)):
    """Complete sample websites with made-up details. Each says on top that it is a sample."""
    made = []
    for details in which:
        slug = book.save(details)["slug"]
        book.set_stock(slug, (SAMPLE / details["stock_file"]).read_bytes())
        book.set_photo(slug, (SAMPLE / "pharmacist.png").read_bytes())
        made.append(book.view(slug))
    return made
