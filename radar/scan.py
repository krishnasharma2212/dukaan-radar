"""Sweeps a circle on the map, cell by cell.

Google Maps shows at most a few pages for one search, so asking once for a whole city misses most
shops. We start with one big cell; whenever a cell is still full after its last page, it is cut
into four smaller ones. Crowded markets get searched finely, empty fields cost one request.
"""

import random
import re
import statistics
import threading
import time

from . import classify, geo, gmaps, phones

PAGES = 3               # result pages read per cell before splitting it
SMALLEST_KM = 0.7       # never cut a cell below this
MAX_REQUESTS = 500      # one sitting, checked between cells
PAUSE = (1.2, 2.4)      # seconds between requests


def in_circle(cell, lat, lng, radius_km):
    """Does this square touch the circle at all?"""
    corner = cell["km"] * 0.7072
    return geo.km(lat, lng, cell["lat"], cell["lng"]) <= radius_km + corner


def split(cell):
    """Four children, each half as wide."""
    q = cell["km"] / 4
    for east, north in ((-q, q), (q, q), (-q, -q), (q, -q)):
        lat, lng = geo.shift(cell["lat"], cell["lng"], east, north)
        yield {"query": cell["query"], "lat": lat, "lng": lng, "km": cell["km"] / 2}


class Sweep(threading.Thread):
    """One scan. `emit(kind, data)` hears 'cell', 'shop', 'progress', 'moved' and 'end'."""

    def __init__(self, place, kinds, radius_km, emit, search=gmaps.search, pause=None,
                 cells=None, seconds=0, max_requests=MAX_REQUESTS):
        super().__init__(daemon=True)
        self.place, self.kinds, self.radius = dict(place), list(kinds), float(radius_km)
        self.emit, self.search, self.pause = emit, search, PAUSE if pause is None else pause
        self.max_requests = max_requests
        self.halt = threading.Event()
        self.seen, self.spots = set(), {}
        self.requests = self.done = self.found = 0
        self.cells = list(cells) if cells else None
        self.state = "running"
        self.earlier, self.began = seconds, time.monotonic()

    @property
    def seconds(self):
        """Time spent scanning, without the pauses in between."""
        return round(self.earlier + time.monotonic() - self.began)

    # ------------------------------------------------------------------ the sweep

    def run(self):
        reason = ""
        try:
            if self.cells is None:
                self._aim()
                self.cells = self._first_cells()
            while self.cells and not self.halt.is_set():
                if self.requests >= self.max_requests:
                    reason, self.state = "limit", "paused"
                    break
                cell = self.cells.pop(0)
                try:
                    self._cell(cell)
                except Exception:
                    self.cells.insert(0, cell)       # so "aage badhao" starts right here
                    raise
                self.done += 1
                self._progress()
            else:
                self.state = "stopped" if self.cells else "done"
        except _Stopped:
            self.state = "stopped"
        except gmaps.Blocked as e:
            self.state, reason = "blocked", str(e)
        except gmaps.Offline as e:
            self.state, reason = "offline", str(e)
        except gmaps.Changed as e:
            self.state, reason = "changed", str(e)
        self.emit("end", {"state": self.state, "reason": reason, "requests": self.requests, "found": self.found,
                          "left": len(self.cells or []), "seconds": self.seconds})

    def stop(self):
        self.halt.set()

    def _aim(self):
        """When only a district was found, let the shops themselves show where the town is."""
        if not self.place.get("rough"):
            return
        query = classify.KINDS[self.kinds[0]]["queries"][0]
        hits = self._ask(f"{query} in {self.place['label']}", self.place["lat"], self.place["lng"], 40000, 0)
        if len(hits) >= 5:
            self.place["lat"] = statistics.median(h["lat"] for h in hits)
            self.place["lng"] = statistics.median(h["lng"] for h in hits)
            self.place["rough"] = False
            self.emit("moved", {"lat": self.place["lat"], "lng": self.place["lng"]})

    def _first_cells(self):
        cells = []
        for kind in self.kinds:
            for query in classify.KINDS[kind]["queries"]:
                cells.append({"query": query, "lat": self.place["lat"], "lng": self.place["lng"],
                              "km": self.radius * 2})
        return cells

    def _ask(self, query, lat, lng, span_m, offset):
        if self.requests:
            self.halt.wait(random.uniform(*self.pause))
        for attempt in range(3):
            try:
                self.requests += 1
                return self.search(query, lat, lng, span_m, offset)
            except gmaps.Offline:
                if attempt == 2 or self.halt.is_set():
                    raise
                self.halt.wait(3 * (attempt + 1))

    def _cell(self, cell):
        corner = cell["km"] * 0.7072
        full = True
        self.emit("cell", {k: cell[k] for k in ("lat", "lng", "km")})
        for page in range(PAGES):
            if self.halt.is_set():
                raise _Stopped
            hits = self._ask(cell["query"], cell["lat"], cell["lng"], cell["km"] * 1000,
                             page * gmaps.PER_PAGE)
            inside = 0
            for shop in hits:
                self._add(shop)
                inside += geo.km(cell["lat"], cell["lng"], shop["lat"], shop["lng"]) <= corner
            self._progress()
            if len(hits) < gmaps.PER_PAGE - 3 or inside < len(hits) / 2:
                full = False                         # the list ran out, or ran out of this cell
                break
        if full and cell["km"] / 2 >= SMALLEST_KM:
            children = [c for c in split(cell)
                        if in_circle(c, self.place["lat"], self.place["lng"], self.radius)]
            self.cells.extend(children)
            # bigger cells first, then from the middle outwards: that is how a radar should look
            self.cells.sort(key=lambda c: (-round(c["km"], 3),
                                           geo.km(self.place["lat"], self.place["lng"], c["lat"], c["lng"])))

    # ------------------------------------------------------------------ results

    def _add(self, shop):
        if not shop.get("id") or shop["id"] in self.seen:
            return
        away = geo.km(self.place["lat"], self.place["lng"], shop["lat"], shop["lng"])
        if away > self.radius:
            return
        kind = classify.kind_of(shop, self.kinds)
        if not kind or self._twin(shop):
            return
        self.seen.add(shop["id"])
        shop.update(kind=kind, km=round(away, 2), web_kind=classify.web_kind(shop.get("website")),
                    skip=classify.skip_reason(shop))
        shop["score"] = classify.score(shop)
        self.found += 1
        self.emit("shop", shop)

    def remember(self, shop):
        """A shop found before the scan was interrupted."""
        self._twin(shop)
        self.seen.add(shop["id"])
        self.found += 1

    def _twin(self, shop):
        """The same shop listed twice: same number or same name, a few steps apart."""
        keys = [k for k in (phones.digits(shop.get("phone")), re.sub(r"\W", "", shop["name"].lower())) if k]
        for key in keys:
            for lat, lng in self.spots.get(key, ()):
                if geo.km(lat, lng, shop["lat"], shop["lng"]) < 0.15:
                    self.seen.add(shop["id"])
                    return True
        for key in keys:
            self.spots.setdefault(key, []).append((shop["lat"], shop["lng"]))
        return False

    def _progress(self):
        left = len(self.cells or [])
        self.emit("progress", {"done": self.done, "total": self.done + left, "requests": self.requests,
                               "found": self.found})


class _Stopped(Exception):
    pass
