"""Aaj ki list: one walk, one neighbourhood, a number of shops you can really visit in a day."""

from .classify import needs_website
from .geo import km

WALK_KM = 0.9


def todays_list(shops, size=15):
    """The densest patch of shops nobody has spoken to yet, in walking order."""
    open_shops = [s for s in shops if s["status"] == "new" and needs_website(s)]
    if not open_shops:
        return []

    def patch(middle):
        near = [s for s in open_shops if km(middle["lat"], middle["lng"], s["lat"], s["lng"]) <= WALK_KM]
        return sorted(near, key=lambda s: -(s["score"] or 0))[:size]

    # the best 60 shops as possible middles is plenty, and keeps a big city instant
    middles = sorted(open_shops, key=lambda s: -(s["score"] or 0))[:60]
    best = max(map(patch, middles), key=lambda group: sum(s["score"] or 0 for s in group))
    return walk(best)


def walk(shops):
    """Nearest next shop each time, starting from the edge: no zig-zag."""
    if len(shops) < 3:
        return list(shops)
    mid = (sum(s["lat"] for s in shops) / len(shops), sum(s["lng"] for s in shops) / len(shops))
    left = list(shops)
    here = max(left, key=lambda s: km(*mid, s["lat"], s["lng"]))
    route = [here]
    left.remove(here)
    while left:
        here = min(left, key=lambda s: km(here["lat"], here["lng"], s["lat"], s["lng"]))
        route.append(here)
        left.remove(here)
    return route
