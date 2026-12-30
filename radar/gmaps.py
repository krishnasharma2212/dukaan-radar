"""Google Maps search over plain HTTP: no browser, no API key, standard library only.

The Maps page fills its result list from /search?tbm=map. The `pb` parameter says which fields to
send; pb_template.txt holds one captured from a normal search, and we swap in our own point, zoom
and page. If Google changes the format, `Changed` is raised: see docs/HELP.md.

One request at a time, with a pause between them, and it stops when Google says stop.
"""

import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import AGENT

PER_PAGE = 20
TEMPLATE = Path(__file__).with_name("pb_template.txt")


class Blocked(Exception):
    """Google asked us to stop. We stop: no captcha solving, no proxies."""


class Changed(Exception):
    """The reply no longer looks like a result list."""


class Offline(Exception):
    pass


def build_pb(lat, lng, span_m, offset, template=None):
    pb = template or TEMPLATE.read_text(encoding="ascii").strip()
    pb = re.sub(r"!1d[\d.]+!2d[\d.-]+!3d[\d.-]+",
                f"!1d{span_m:.1f}!2d{lng:.6f}!3d{lat:.6f}", pb, count=1)
    # a template captured from a first page has no !8i (where to start) yet
    return re.sub(r"!7i\d+(!8i\d+)?", f"!7i{PER_PAGE}!8i{offset}", pb, count=1)


def dig(tree, *path):
    for step in path:
        try:
            tree = tree[step]
        except (IndexError, KeyError, TypeError):
            return None
    return tree


def unwrap(url):
    """Google wraps outside links as /url?q=<real address>&opi=...; give back the real address."""
    if not url:
        return None
    if url.startswith("/url?") or re.match(r"https?://(www\.)?google\.[a-z.]+/url\?", url):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        url = (query.get("q") or query.get("url") or [None])[0]
    return url


def _links(tree, depth=0):
    if isinstance(tree, str):
        if tree.startswith(("http", "/url?")):
            yield unwrap(tree)
    elif isinstance(tree, list) and depth < 9:
        for branch in tree:
            yield from _links(branch, depth + 1)


def _phone(place):
    """The +91 form when there is one, else whatever is shown on the listing."""
    for pair in dig(place, 178, 0, 1) or []:
        if isinstance(pair, list) and len(pair) > 1 and pair[1] == 2:
            return pair[0]
    return dig(place, 178, 0, 0)


def parse_place(place):
    links = [x for x in _links(dig(place, 75)) if x]
    reviews = dig(place, 4, 8)
    return {
        "id": dig(place, 78) or dig(place, 10),
        "name": dig(place, 11),
        "address": dig(place, 39),
        "area": dig(place, 14),
        "lat": dig(place, 9, 2),
        "lng": dig(place, 9, 3),
        "phone": _phone(place),
        "website": unwrap(dig(place, 7, 0)),
        "whatsapp": next((x for x in links if re.search(r"wa\.me|whatsapp\.com|wa\.link", x)), None),
        "rating": dig(place, 4, 7),
        "reviews": reviews if reviews is not None else dig(place, 37, 1),
        "categories": [c for c in (dig(place, 13) or []) if isinstance(c, str)],
        "source": "google",
    }


def parse(text):
    """All places in one reply. An empty list is a valid answer: nothing more here."""
    body = text.split("\n", 1)[1] if text.startswith(")]}'") else text
    try:
        data = json.loads(body)
    except ValueError as e:
        raise Changed("reply is not the usual list") from e
    found = []
    for row in dig(data, 64) or []:
        place = dig(row, 1)
        if dig(place, 11) and dig(place, 9, 2) is not None:
            found.append(parse_place(place))
    return found


def search(query, lat, lng, span_m, offset=0, timeout=40):
    """One page (up to 20) of Google Maps results around a point."""
    url = "https://www.google.com/search?" + urllib.parse.urlencode({
        "tbm": "map", "authuser": "0", "hl": "en", "gl": "in", "q": query,
        "pb": build_pb(lat, lng, span_m, offset)})
    request = urllib.request.Request(url, headers={"User-Agent": AGENT,
                                                   "Accept-Language": "en-IN,en;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            if "/sorry/" in reply.geturl() or "consent.google" in reply.geturl():
                raise Blocked("Google ne rok diya")
            return parse(reply.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise Blocked(f"Google ne rok diya (HTTP {e.code})") from e
        raise Changed(f"HTTP {e.code}") from e
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
        raise Offline(str(getattr(e, "reason", e))) from e


def works():
    """Does the template still work? Two pages of something that certainly exists, and not the same page twice."""
    pages = [{shop["id"] for shop in search("pharmacy", 28.6315, 77.2167, 4000, start)} for start in (0, PER_PAGE)]
    return bool(pages[0]) and bool(pages[1] - pages[0])
