"""OpenStreetMap as a second source. Free to reuse (ODbL, credit OpenStreetMap), but small towns are
thin: most shops there have not been added by anyone yet."""

import json
import urllib.error
import urllib.parse
import urllib.request

from . import AGENT, gmaps

OVERPASS = "https://overpass-api.de/api/interpreter"
TAGS = {"medical": '["amenity"="pharmacy"]', "hospital": '["amenity"~"^(hospital|clinic)$"]'}


def fetch(kinds, lat, lng, radius_km, timeout=60):
    around = f"(around:{int(radius_km * 1000)},{lat:.5f},{lng:.5f})"
    query = "[out:json][timeout:50];(" + "".join(f"nwr{TAGS[k]}{around};" for k in kinds) + ");out center tags;"
    request = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": query}).encode(),
                                     headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            data = json.loads(reply.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise gmaps.Offline(f"OpenStreetMap se jawab nahi aaya: {e}") from e
    return [shop for shop in map(_shop, data.get("elements", [])) if shop]


def _shop(item):
    tags = item.get("tags", {})
    spot = item if "lat" in item else item.get("center", {})
    if not tags.get("name") or "lat" not in spot:
        return None
    street = [tags.get("addr:" + part) for part in ("housenumber", "street", "suburb", "city", "postcode")]
    kind = "Pharmacy" if tags.get("amenity") == "pharmacy" else "Hospital"
    return {
        "id": f"osm-{item['type']}-{item['id']}", "name": tags["name"],
        "address": ", ".join(filter(None, street)) or None, "area": tags.get("addr:suburb"),
        "lat": spot["lat"], "lng": spot["lon"],
        "phone": tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile"),
        "website": tags.get("website") or tags.get("contact:website"), "whatsapp": tags.get("contact:whatsapp"),
        "rating": None, "reviews": None, "categories": [kind], "source": "osm",
    }


def as_search(kinds, place, radius_km):
    """Looks like gmaps.search to the sweep: one reply with everything, then nothing."""
    waiting = {"hits": None}

    def search(query, lat, lng, span_m, offset=0):
        if waiting["hits"] is None:
            waiting["hits"] = fetch(kinds, place["lat"], place["lng"], radius_km)
            return waiting["hits"]
        return []
    return search
