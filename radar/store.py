"""Everything you find stays on your computer: data/radar.sqlite."""

import json
import os
import sqlite3
import threading
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("RADAR_DATA") or ROOT / "data")

STATUSES = {
    "new": "Naya",
    "talked": "Baat hui",
    "later": "Dobara aana",
    "client": "Client",
    "no": "Mana kiya",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops (
  id TEXT PRIMARY KEY, name TEXT, kind TEXT, categories TEXT, address TEXT, area TEXT,
  lat REAL, lng REAL, phone TEXT, whatsapp TEXT, website TEXT, web_kind TEXT,
  rating REAL, reviews INTEGER, skip TEXT, score INTEGER, source TEXT,
  status TEXT DEFAULT 'new', note TEXT DEFAULT '', status_on TEXT, first_seen TEXT, last_seen TEXT);
CREATE TABLE IF NOT EXISTS scans (
  id INTEGER PRIMARY KEY, label TEXT, lat REAL, lng REAL, radius REAL, kinds TEXT, source TEXT,
  started TEXT, seconds INTEGER DEFAULT 0, state TEXT, requests INTEGER DEFAULT 0, cells TEXT);
CREATE TABLE IF NOT EXISTS found (scan INTEGER, shop TEXT, km REAL, PRIMARY KEY (scan, shop));
CREATE TABLE IF NOT EXISTS places (query TEXT PRIMARY KEY, answer TEXT);
"""
FIELDS = ("id", "name", "kind", "address", "area", "lat", "lng", "phone", "whatsapp", "website",
          "web_kind", "rating", "reviews", "skip", "score", "source")


class Store:
    def __init__(self, folder=None):
        self.folder = Path(folder or DATA)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.folder / "radar.sqlite", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.lock, self.db:
            self.db.executescript(SCHEMA)
            # a scan that was running when the window closed can be continued
            self.db.execute("UPDATE scans SET state='paused' WHERE state='running'")

    def close(self):
        with self.lock:
            self.db.close()

    def rows(self, sql, *args):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    # ------------------------------------------------------------------ scans

    def new_scan(self, place, radius, kinds, source):
        with self.lock, self.db:
            return self.db.execute(
                "INSERT INTO scans (label, lat, lng, radius, kinds, source, started, state) "
                "VALUES (?,?,?,?,?,?,?,'running')",
                (place["label"], place["lat"], place["lng"], radius, ",".join(kinds), source, _now())).lastrowid

    def save_scan(self, scan, **values):
        if "cells" in values:
            values["cells"] = json.dumps(values["cells"] or [])
        names = ", ".join(f"{k}=?" for k in values)
        with self.lock, self.db:
            self.db.execute(f"UPDATE scans SET {names} WHERE id=?", (*values.values(), scan))

    def scan(self, scan=None):
        found = (self.rows("SELECT * FROM scans WHERE id=?", scan) if scan
                 else self.rows("SELECT * FROM scans ORDER BY id DESC LIMIT 1"))
        if not found:
            return None
        found[0]["cells"] = json.loads(found[0]["cells"] or "[]")
        found[0]["kinds"] = found[0]["kinds"].split(",")
        return found[0]

    def scans(self):
        return self.rows("SELECT id, label, radius, kinds, state, started, (SELECT COUNT(*) FROM found "
                         "WHERE scan=scans.id) AS found FROM scans ORDER BY id DESC")

    def place(self, query, answer=None):
        """Remembers looked-up places, so the same city is never asked twice."""
        key = " ".join(query.lower().split())
        if answer is None:
            hit = self.rows("SELECT answer FROM places WHERE query=?", key)
            return json.loads(hit[0]["answer"]) if hit else None
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO places VALUES (?,?)", (key, json.dumps(answer)))

    # ------------------------------------------------------------------ shops

    def add_shop(self, shop, scan):
        """New shop, or fresh details for a known one. Your status and note are never touched."""
        values = {k: shop.get(k) for k in FIELDS}
        values.update(categories=" | ".join(shop.get("categories") or []), last_seen=_now())
        names = list(values)
        with self.lock, self.db:
            self.db.execute(
                f"INSERT INTO shops ({', '.join(names)}, first_seen) VALUES ({', '.join('?' * len(names))}, ?) "
                f"ON CONFLICT(id) DO UPDATE SET {', '.join(f'{n}=excluded.{n}' for n in names if n != 'id')}",
                (*values.values(), _now()))
            self.db.execute("INSERT OR REPLACE INTO found VALUES (?,?,?)", (scan, shop["id"], shop.get("km")))
        return self.shop(shop["id"], scan)

    def shop(self, shop, scan=None):
        """One shop; `km` is its distance from the middle of that scan."""
        found = self.rows("SELECT shops.*, found.km FROM shops LEFT JOIN found ON found.shop=shops.id AND found.scan=? "
                          "WHERE shops.id=?", scan, shop)
        return found[0] if found else None

    def shops(self, scan=None):
        """Everything one scan found, or everything there is."""
        if scan:
            return self.rows("SELECT shops.*, found.km FROM found JOIN shops ON shops.id=found.shop "
                             "WHERE found.scan=? ORDER BY score DESC, km", scan)
        return self.rows("SELECT * FROM shops ORDER BY score DESC, name")

    def mark(self, shop, status=None, note=None):
        if status is not None and status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        with self.lock, self.db:
            if status is not None:
                self.db.execute("UPDATE shops SET status=?, status_on=? WHERE id=?",
                                (status, date.today().isoformat(), shop))
            if note is not None:
                self.db.execute("UPDATE shops SET note=? WHERE id=?", (note[:2000], shop))


def _now():
    return datetime.now().isoformat(timespec="seconds")
