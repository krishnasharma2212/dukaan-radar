"""The app itself: a small web server that only this computer can reach."""

import json
import mimetypes
import queue
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import __version__, classify, clients, demo, export, geo, osm, phones, publish, scan, site, store, today

WEB = Path(__file__).with_name("web")
TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
RADII = (1, 2, 3, 5, 8, 10)
DEMO_PAUSE = (0.05, 0.12)        # slow enough to watch
MAX_BODY = 16 * 1024 * 1024


class Radar:
    """Everything behind the screen: the list, the running scan, the clients."""

    def __init__(self, folder=None, search=None, is_demo=False):
        self.store = store.Store(folder)
        self.clients = clients.Clients(self.store.folder)
        self.search, self.is_demo = search, is_demo
        self.sweep = self.scan_id = self.running_id = None
        self.listeners, self.lock = set(), threading.RLock()

    # ------------------------------------------------------------------ live events

    def tell(self, kind, data):
        for box in list(self.listeners):
            box.put((kind, data))

    def _hear(self, scan_id):
        def emit(kind, data):
            if kind == "shop":
                data = shown(self.store.add_shop(data, scan_id))
            elif kind == "moved":
                self.store.save_scan(scan_id, lat=data["lat"], lng=data["lng"])
            elif kind == "end":
                self.store.save_scan(scan_id, state=data["state"], requests=data["requests"],
                                     seconds=data["seconds"], cells=self.sweep.cells)
            self.tell(kind, data)
        return emit

    # ------------------------------------------------------------------ scanning

    def start(self, ask):
        with self.lock:
            if self.sweep and self.sweep.is_alive():
                raise ValueError("Ek scan chal raha hai. Pehle usse roko.")
            kinds = [k for k in ask.get("kinds") or [] if k in classify.KINDS] or ["medical"]
            radius = min(max(float(ask.get("radius") or 3), 0.5), 10)
            source = "osm" if ask.get("source") == "osm" else "google"
            words = str(ask.get("place") or "")[:200]
            place = self.store.place(words)
            if not place:
                place = geo.find_place(words)
                self.store.place(words, place)
            self.scan_id = self.store.new_scan(place, radius, kinds, source)
            self._go(place, kinds, radius, source)
            return self.state()

    def resume(self):
        with self.lock:
            if self.sweep and self.sweep.is_alive():
                return self.state()
            last = self.store.scan()
            if not last or not last["cells"]:
                raise ValueError("Aage badhane ko kuch bacha nahi hai.")
            self.scan_id = last["id"]
            self.store.save_scan(last["id"], state="running")
            self._go(last, last["kinds"], last["radius"], last["source"], last["cells"], last["seconds"])
            return self.state()

    def _go(self, place, kinds, radius, source, cells=None, seconds=0):
        extra, self.running_id = {}, self.scan_id
        if self.search:
            extra = {"search": self.search, "pause": DEMO_PAUSE}
        elif source == "osm":
            extra = {"search": osm.as_search(kinds, place, radius), "pause": (0, 0)}
        self.sweep = scan.Sweep(place, kinds, radius, self._hear(self.scan_id), cells=cells, seconds=seconds, **extra)
        if cells:
            for old in self.store.shops(self.scan_id):
                self.sweep.remember(old)
        self.sweep.start()

    def stop(self):
        if self.sweep:
            self.sweep.stop()
        return {"ok": True}

    # ------------------------------------------------------------------ what the screen needs

    def found(self):
        """The scan on the screen, and its shops."""
        current = self.store.scan(self.scan_id)
        return current, self.store.shops(current["id"]) if current else []

    def state(self):
        current, shops = self.found()
        running = bool(self.sweep and self.sweep.is_alive())
        if current:
            current["left"] = len(current.pop("cells"))
            if running and current["id"] == self.running_id:
                current["seconds"] = self.sweep.seconds
        return {
            "version": __version__, "demo": self.is_demo, "tiles": TILES, "radii": RADII,
            "kinds": {k: v["label"] for k, v in classify.KINDS.items()}, "statuses": store.STATUSES,
            "scan": current, "running": running, "scans": self.store.scans(), "shops": [shown(s) for s in shops],
            "clients": self.clients.all(),
        }


def shown(shop):
    """A shop as the screen wants it."""
    return {**shop, "phone": phones.show(shop["phone"]), "dial": phones.dial(shop["phone"]),
            "wa": phones.whatsapp(shop["phone"]), "needs": classify.needs_website(shop),
            "map": export.maps_link(shop)}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    radar = None

    def log_message(self, *args):
        pass

    # ------------------------------------------------------------------ safety

    def _allowed(self):
        """Only pages served by this app may talk to it: no other website, no other computer."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origin = self.headers.get("Origin")
        port = self.server.server_address[1]
        ours = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        return host in ("127.0.0.1", "localhost") and (origin is None or origin in ours)

    def _body(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            self.close_connection = True
            raise ValueError("File bahut badi hai.")
        return self.rfile.read(size)

    # ------------------------------------------------------------------ answers

    def _send(self, body, kind="application/json; charset=utf-8", code=200, **headers):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _file(self, base, name):
        path = (base / name).resolve()
        if base.resolve() not in path.parents or not path.is_file():
            return self._send({"error": "nahi mila"}, code=404)
        kind = {".js": "text/javascript", ".zip": "application/zip"}.get(
            path.suffix, mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self._send(path.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text/") else ""))

    def _events(self):
        box = queue.Queue()
        self.radar.listeners.add(box)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            while True:
                try:
                    kind, data = box.get(timeout=15)
                    self.wfile.write(f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": hello\n\n")
                self.wfile.flush()
        except (ConnectionError, OSError):
            pass
        finally:
            self.radar.listeners.discard(box)

    # ------------------------------------------------------------------ routes

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        self._run(self._get)

    def do_POST(self):
        self._run(self._post)

    def _run(self, route):
        if not self._allowed():
            self.close_connection = True
            return self._send({"error": "sirf isi computer se"}, code=403)
        try:
            route()
        except (ConnectionError, BrokenPipeError):
            pass
        except (ValueError, KeyError, TypeError, geo.PlaceNotFound, publish.PublishError) as e:
            self._send({"error": str(e) or type(e).__name__}, code=400)
        except Exception as e:                           # a full disk, a locked file: say it, keep running
            traceback.print_exc()
            self._send({"error": f"Kuch gadbad hui: {e}"}, code=500)

    def _get(self):
        url = urlsplit(self.path)
        path, radar = unquote(url.path), self.radar
        ask = {k: v[0] for k, v in parse_qs(url.query).items()}
        if path == "/":
            return self._file(WEB, "index.html")
        if path.startswith("/web/"):
            return self._file(WEB, path[5:])
        if path == "/api/state":
            return self._send(radar.state())
        if path == "/api/events":
            return self._events()
        if path == "/api/today":
            return self._send([shown(s) for s in today.todays_list(radar.found()[1], int(ask.get("size") or 15))])
        if path == "/api/export.csv":
            shops = radar.store.shops() if ask.get("all") else radar.found()[1]
            return self._send(export.to_csv(shops), "text/csv; charset=utf-8",
                              Content_Disposition='attachment; filename="dukaan-radar.csv"')
        m = re.fullmatch(r"/client/([a-z0-9-]+)/(site/(.*)|site\.zip|poster\.html)", path)
        if m:
            folder = radar.clients.folder(m.group(1))
            return self._file(folder, "site/index.html" if m.group(2) == "site/" else m.group(2))
        self._send({"error": "nahi mila"}, code=404)

    def _post(self):
        path, radar, body = urlsplit(self.path).path, self.radar, self._body()
        m = re.fullmatch(r"/api/client/([a-z0-9-]+)/(stock|photo|publish|published)", path)
        if m and m.group(2) == "stock":
            return self._send({**radar.clients.set_stock(m.group(1), body), "client": radar.clients.view(m.group(1))})
        if m and m.group(2) == "photo":
            radar.clients.set_photo(m.group(1), body)
            return self._send(radar.clients.view(m.group(1)))

        ask = json.loads(body or b"{}")
        if path == "/api/scan":
            return self._send(radar.start(ask))
        if path == "/api/scan/stop":
            return self._send(radar.stop())
        if path == "/api/scan/resume":
            return self._send(radar.resume())
        if path == "/api/scan/open":
            radar.scan_id = int(ask["id"])
            return self._send(radar.state())
        if path == "/api/shop":
            radar.store.mark(ask["id"], ask.get("status"), ask.get("note"))
            current = radar.store.scan(radar.scan_id)
            shop = radar.store.shop(ask["id"], current and current["id"])
            return self._send(shown(shop) if shop else {"error": "nahi mila"}, code=200 if shop else 404)
        if path == "/api/client":
            return self._send(radar.clients.save(ask, ask.get("slug") or None))
        if path == "/api/sample":
            return self._send(demo.fill(radar.clients, [demo.CLIENT])[0])
        if path == "/api/cloudflare/login":
            publish.login()
            return self._send({"ok": True})
        if m and m.group(2) == "published":
            radar.clients.published(m.group(1), ask.get("url"))
            return self._send(radar.clients.view(m.group(1)))
        if m and m.group(2) == "publish":
            name = m.group(1)
            shop = radar.clients.load(name)
            old = re.fullmatch(r"https://([a-z0-9-]+)\.pages\.dev", shop.get("url") or "")
            project = site.slug(ask.get("project") or shop.get("project") or (old and old.group(1)) or name)
            url = publish.publish(radar.clients.build(name), project)
            own = shop.get("url") if shop.get("url") and not old else None      # keep a custom domain
            radar.clients.save({"project": project}, name)
            radar.clients.published(name, own or url)
            return self._send(radar.clients.view(name))
        self._send({"error": "nahi mila"}, code=404)


def make(radar, port=8787):
    """A server on the first free port from 8787 upwards."""
    handler = type("RadarHandler", (Handler,), {"radar": radar})
    for candidate in ([0] if port == 0 else range(port, port + 20)):
        try:
            return ThreadingHTTPServer(("127.0.0.1", candidate), handler)
        except OSError:
            continue
    raise OSError("8787 se 8806 tak koi port khaali nahi hai")
