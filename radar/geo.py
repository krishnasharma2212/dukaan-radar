"""Distances on the map, and turning "Rampur" or "244901" into a point."""

import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request

from . import AGENT

NOMINATIM = "https://nominatim.openstreetmap.org/search"

# "Rampur" is a town and a district. People mean the town, so settlements come first.
SETTLEMENTS = ("city", "town", "suburb", "village", "neighbourhood", "quarter", "municipality",
               "borough", "hamlet", "postcode")


class PlaceNotFound(Exception):
    pass


def km(lat1, lng1, lat2, lng2):
    """Straight-line distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def shift(lat, lng, east_km, north_km):
    """The point that many kilometres east and north of here."""
    return (lat + north_km / 110.574,
            lng + east_km / (111.320 * math.cos(math.radians(lat))))


def coords_in(text):
    """Coordinates typed or pasted by hand: '28.80, 79.02' or a Google Maps link."""
    for pattern in (r"@(-?\d{1,2}\.\d+),(-?\d{1,3}\.\d+)",
                    r"^\s*(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{1,3}\.\d+)\s*$"):
        m = re.search(pattern, text)
        if m:
            lat, lng = float(m.group(1)), float(m.group(2))
            if abs(lat) <= 90 and abs(lng) <= 180:
                return lat, lng
    return None


def find_place(text, timeout=20):
    """{'label', 'lat', 'lng', 'rough'} for a city, area, pincode, coordinates or Google Maps link.

    `rough` means only a district was found: its middle can be 20 km from the town itself."""
    text = (text or "").strip()
    if not text:
        raise PlaceNotFound("Sheher, area ya pincode likho.")
    here = coords_in(text)
    if here:
        return {"label": f"{here[0]:.4f}, {here[1]:.4f}", "lat": here[0], "lng": here[1],
                "rough": False}

    ask = {"format": "jsonv2", "limit": 8, "countrycodes": "in", "accept-language": "en"}
    if re.fullmatch(r"[1-9]\d{5}", text.replace(" ", "")):
        ask.update(postalcode=text.replace(" ", ""), country="India")
    else:
        ask["q"] = text
    request = urllib.request.Request(NOMINATIM + "?" + urllib.parse.urlencode(ask),
                                     headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            hits = json.loads(reply.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise PlaceNotFound(f"Jagah dhoondne wali service se jawab nahi aaya ({e}). "
                            "Internet dekho, ya coordinates likho: 28.80, 79.02") from e
    if not hits:
        raise PlaceNotFound(f'"{text}" nahi mila. Saath mein state likho (jaise "Rampur, UP") '
                            "ya pincode daalo.")
    def rank(hit):
        kind = hit.get("addresstype")
        return SETTLEMENTS.index(kind) if kind in SETTLEMENTS else len(SETTLEMENTS)

    best = min(hits, key=rank)                       # min() keeps the first of equals
    rough = rank(best) == len(SETTLEMENTS) and best.get("category") == "boundary"
    if rank(best) == len(SETTLEMENTS):
        best = hits[0]
    parts = [p.strip() for p in best.get("display_name", text).split(",")]
    parts = [p for p in parts if p != "India" and not p.isdigit()]
    label = ", ".join(dict.fromkeys(parts[:1] + parts[-1:])) or text
    return {"label": label, "lat": float(best["lat"]), "lng": float(best["lon"]), "rough": rough}
