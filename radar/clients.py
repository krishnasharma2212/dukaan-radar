"""The shops you look after. Each one is a folder: data/clients/<slug>/

    shop.json      the details you typed          stock.json   the last stock file, read
    photo.jpg      the pharmacist                 poster.html  A4 sheet with the QR
    site/          the website: upload this folder (site.zip is the same thing, zipped)
"""

import hashlib
import json
import threading
import zipfile
from datetime import date
from pathlib import Path

from . import site, stock as stockfile
from .store import DATA

WEEK = 7
HEADERS = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Cache-Control: public, max-age=0, must-revalidate
"""
TEXTS = ("name", "name_hi", "type", "theme", "phone", "whatsapp", "address", "city", "hours", "licences",
         "holder", "url", "project", "place_id")
FLAGS = ("hide_qty", "hide_mrp", "sample")
PHOTOS = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}


class ClientError(ValueError):
    pass


def _put(path, content):
    """Same bytes on every computer: no Windows line ends in a website."""
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


class Clients:
    def __init__(self, folder=None):
        self.lock = threading.RLock()                   # two fields saved at once must not overwrite each other
        self.root = Path(folder or DATA) / "clients"
        self.root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ files

    def folder(self, name):
        if not name or name != site.slug(name):
            raise ClientError(f"galat client: {name!r}")
        return self.root / name

    def names(self):
        return sorted(p.parent.name for p in self.root.glob("*/shop.json"))

    def load(self, name):
        path = self.folder(name) / "shop.json"
        if not path.exists():
            raise ClientError("Ye client nahi mila")
        return json.loads(path.read_text(encoding="utf-8"))

    def stock(self, name):
        path = self.folder(name) / "stock.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def photo(self, name):
        return next(iter(sorted(self.folder(name).glob("photo.*"))), None)

    def _write(self, name, shop):
        folder = self.folder(name)
        folder.mkdir(parents=True, exist_ok=True)
        _put(folder / "shop.json", json.dumps(shop, ensure_ascii=False, indent=2))

    # ------------------------------------------------------------------ changes

    def save(self, details, name=None):
        """Create or update a client from the form, then rebuild its website. Only the given fields change."""
        with self.lock:
            return self._save(details, name)

    def _save(self, details, name):
        shop = self.load(name) if name else {"made_on": date.today().isoformat()}
        for key in TEXTS:
            if key in details:
                shop[key] = " ".join(str(details[key] or "").split())[:300]
        for key in FLAGS:
            if key in details:
                shop[key] = bool(details[key])
        for key in ("lat", "lng"):
            if details.get(key) is not None:
                shop[key] = float(details[key])
        if "pharmacist" in details:
            person = details["pharmacist"] or {}
            shop["pharmacist"] = {k: " ".join(str(person.get(k) or "").split())[:200] for k in ("name", "reg_no")}
        if not shop.get("name"):
            raise ClientError("Dukaan ka naam likho.")
        if shop.get("url"):
            shop["url"] = site.web_address(shop["url"])
            if not shop["url"]:
                raise ClientError("Website ka pata theek nahi hai. Aise likho: https://dukaan.pages.dev")
        shop["type"] = "hospital" if shop.get("type") == "hospital" else "retail"
        name = name or self._new_name(shop)
        self._write(name, shop)
        self.build(name)
        return self.view(name)

    def _new_name(self, shop):
        base = site.slug(f"{shop['name']} {shop.get('city', '')}") or "dukaan"
        name, n = base, 2
        while (self.root / name).exists():
            name, n = f"{base}-{n}", n + 1
        return name

    def set_stock(self, name, data):
        """Read a new stock file. The old one stays if this one can't be read."""
        fresh = stockfile.read(data)
        with self.lock:
            shop, before = self.load(name), self.stock(name)
            _put(self.folder(name) / "stock.json", json.dumps(fresh, ensure_ascii=False))
            shop["stock_on"] = date.today().isoformat()
            self._write(name, shop)
            self.build(name)
        return {"items": len(fresh["items"]), "empty": fresh["empty"], "columns": fresh["columns"],
                "before": len(before["items"]) if before else None}

    def set_photo(self, name, data):
        kind = next((ext for magic, ext in PHOTOS.items() if data.startswith(magic)), None)
        if not kind or len(data) > 8 * 1024 * 1024:
            raise ClientError("Photo JPG, PNG ya WebP ho, 8 MB se chhoti.")
        with self.lock:
            self.load(name)
            for old in self.folder(name).glob("photo.*"):
                old.unlink()
            _put(self.folder(name) / f"photo.{kind}", data)
            self.build(name)

    def published(self, name, url=None):
        """What is in site/ right now is what visitors see."""
        with self.lock:
            shop = self.load(name)
            shop["url"] = site.web_address(url or shop.get("url"))
            if not shop["url"]:
                raise ClientError("Pehle website ka pata likho, jaise https://dukaan.pages.dev")
            shop["live_on"], shop["live_mark"] = date.today().isoformat(), self._mark(name)
            self._write(name, shop)
            self.build(name)                            # the poster needs the address

    # ------------------------------------------------------------------ build

    def build(self, name):
        """Writes site/, site.zip and, once the address is known, poster.html."""
        folder, shop, photo = self.folder(name), self.load(name), self.photo(name)
        files = {"index.html": site.page(shop, self.stock(name), photo.name if photo else None), "_headers": HEADERS}
        if photo:
            files[photo.name] = photo.read_bytes()
        out = folder / "site"
        out.mkdir(exist_ok=True)
        for old in out.iterdir():
            if old.name not in files:
                old.unlink()
        for file, content in files.items():
            _put(out / file, content)
        with zipfile.ZipFile(folder / "site.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
            for file in sorted(files):
                bundle.write(out / file, file)
        sheet = folder / "poster.html"
        if site.web_address(shop.get("url")):
            _put(sheet, site.poster(shop))
        elif sheet.exists():
            sheet.unlink()
        return out

    def _mark(self, name):
        """A fingerprint of site/, to notice when the website online is older than this one."""
        mark = hashlib.sha1()
        for file in sorted((self.folder(name) / "site").glob("*")):
            mark.update(file.name.encode() + file.read_bytes())
        return mark.hexdigest()

    # ------------------------------------------------------------------ what the screen shows

    def view(self, name):
        shop, stock, photo = self.load(name), self.stock(name), self.photo(name)
        age = (date.today() - date.fromisoformat(shop["stock_on"])).days if shop.get("stock_on") else None
        points = site.checklist(shop, stock, bool(photo))
        return {
            **shop, "slug": name, "photo": photo.name if photo else None,
            "items": len(stock["items"]) if stock else 0, "stock_age": age,
            "due": age is None or age >= WEEK,
            "waiting": bool(shop.get("live_on")) and shop.get("live_mark") != self._mark(name),
            "checklist": [{"point": p, "text": t, "done": d} for p, t, d in points],
            "ready": all(d for _, _, d in points), "folder": str(self.folder(name)),
        }

    def all(self):
        """Oldest stock first: that is this week's work."""
        views = [self.view(name) for name in self.names()]
        return sorted(views, key=lambda v: (-(v["stock_age"] if v["stock_age"] is not None else 9999), v["name"]))
