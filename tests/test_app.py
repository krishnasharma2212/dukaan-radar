"""The app as the browser sees it, over real HTTP on this computer."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from radar import demo, export, publish, server

SAMPLE = Path(__file__).resolve().parent.parent / "sample"


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.DEMO_PAUSE = (0, 0)
        cls.folder = tempfile.TemporaryDirectory()
        cls.radar = server.Radar(cls.folder.name, search=demo.make_search(demo.town(90)), is_demo=True)
        cls.radar.store.place("Namuna Nagar", demo.CENTRE)
        cls.web = server.make(cls.radar, 0)
        cls.port = cls.web.server_address[1]
        threading.Thread(target=cls.web.serve_forever, daemon=True).start()
        cls.radar.start({"place": "Namuna Nagar", "kinds": ["medical", "hospital"], "radius": 5})
        cls.radar.sweep.join(30)

    @classmethod
    def tearDownClass(cls):
        cls.web.shutdown()
        cls.web.server_close()
        cls.radar.store.close()
        cls.folder.cleanup()

    def ask(self, method, path, body=None, headers=None, raw=False):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        link.request(method, path, body if raw or body is None else json.dumps(body), headers or {})
        reply = link.getresponse()
        data = reply.read()
        link.close()
        return reply, data

    def test_scan_is_there_after_a_restart(self):
        state = json.loads(self.ask("GET", "/api/state")[1])
        self.assertEqual((state["scan"]["state"], state["running"]), ("done", False))
        self.assertGreater(len(state["shops"]), 80)
        again = server.Radar(self.folder.name)
        self.assertEqual(len(again.state()["shops"]), len(state["shops"]))
        again.store.close()

    def test_status_and_note_survive_a_new_scan(self):
        shop = json.loads(self.ask("GET", "/api/state")[1])["shops"][0]
        self.ask("POST", "/api/shop", {"id": shop["id"], "status": "later", "note": "shaam ko aana"})
        self.radar.store.add_shop({**next(s for s in demo.town(90) if s["id"] == shop["id"]), "kind": "medical"}, 1)
        saved = self.radar.store.shop(shop["id"])
        self.assertEqual((saved["status"], saved["note"]), ("later", "shaam ko aana"))
        self.assertEqual(self.ask("POST", "/api/shop", {"id": shop["id"], "status": "xyz"})[0].status, 400)

    def test_only_this_app_can_talk_to_it(self):
        self.assertEqual(self.ask("GET", "/api/state", headers={"Host": "evil.example"})[0].status, 403)
        self.assertEqual(self.ask("POST", "/api/scan/stop", {}, {"Origin": "https://evil.example"})[0].status, 403)
        ours = {"Origin": f"http://127.0.0.1:{self.port}"}
        self.assertEqual(self.ask("POST", "/api/scan/stop", {}, ours)[0].status, 200)

    def test_no_file_outside_its_folders(self):
        for path in ("/web/../server.py", "/web/%2e%2e/server.py", "/client/x/site/../../../radar.sqlite", "/nothing"):
            self.assertIn(self.ask("GET", path)[0].status, (400, 404), path)

    def test_a_website_from_start_to_poster(self):
        shop = json.loads(self.ask("POST", "/api/client", demo.CLIENT)[1])
        base = f"/api/client/{shop['slug']}"
        reply, data = self.ask("POST", base + "/stock", (SAMPLE / "stock.csv").read_bytes(), raw=True)
        self.assertGreater(json.loads(data)["items"], 20)
        self.assertEqual(self.ask("POST", base + "/photo", (SAMPLE / "pharmacist.png").read_bytes(), raw=True)[0].status, 200)
        self.assertEqual(self.ask("GET", f"/client/{shop['slug']}/poster.html")[0].status, 404)
        done = json.loads(self.ask("POST", "/api/client", {"slug": shop["slug"], "url": "namuna.pages.dev"})[1])
        self.assertTrue(done["ready"])
        for part, kind in (("site/", "text/html"), ("site/photo.png", "image/png"), ("site.zip", "application/zip"),
                           ("poster.html", "text/html")):
            reply, _ = self.ask("GET", f"/client/{shop['slug']}/{part}")
            self.assertEqual((reply.status, reply.getheader("Content-Type").split(";")[0]), (200, kind))
        reply, data = self.ask("POST", base + "/stock", b"%PDF-1.4", raw=True)
        self.assertEqual(reply.status, 400)
        self.assertIn("PDF", json.loads(data)["error"])

    def test_publishing_every_week_keeps_one_project(self):
        shop = json.loads(self.ask("POST", "/api/sample", {})[1])
        path = f"/api/client/{shop['slug']}/publish"
        with mock.patch.object(publish, "publish", return_value="https://namuna-4xz.pages.dev") as sent:
            live = json.loads(self.ask("POST", path, {"project": "Namuna"})[1])
            self.assertEqual((live["project"], live["url"], live["waiting"]), ("namuna", "https://namuna-4xz.pages.dev", False))
            self.ask("POST", path, {})
            self.assertEqual([c.args[1] for c in sent.call_args_list], ["namuna", "namuna"])
            self.ask("POST", "/api/client", {"slug": shop["slug"], "url": "namunamedical.in"})
            self.assertEqual(json.loads(self.ask("POST", path, {})[1])["url"], "https://namunamedical.in")

    def test_uploaded_by_hand(self):
        shop = json.loads(self.ask("POST", "/api/sample", {})[1])
        path = f"/api/client/{shop['slug']}/published"
        self.assertEqual(self.ask("POST", path, {"url": ""})[0].status, 400)
        live = json.loads(self.ask("POST", path, {"url": "namuna.pages.dev"})[1])
        self.assertEqual((live["url"], live["waiting"], live["ready"]), ("https://namuna.pages.dev", False, True))

    def test_a_second_scan_leaves_the_first_one_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            radar = server.Radar(folder, search=demo.make_search(demo.town(90)), is_demo=True)
            radar.store.place("Namuna Nagar", demo.CENTRE)
            found = []
            for radius in (5, 2):
                radar.start({"place": "Namuna Nagar", "kinds": ["medical"], "radius": radius})
                radar.sweep.join(30)
                found.append(len(radar.state()["shops"]))
            first = radar.store.scans()[-1]
            self.assertEqual(first["found"], found[0])
            self.assertTrue(0 < found[1] < found[0])
            radar.store.close()

    def test_a_stopped_scan_goes_on_from_there(self):
        with tempfile.TemporaryDirectory() as folder:
            search, calls = demo.make_search(demo.town(90)), []

            def slow_net(*args):
                calls.append(args)
                if len(calls) == 4:
                    radar.sweep.stop()
                return search(*args)
            radar = server.Radar(folder, search=slow_net, is_demo=True)
            radar.store.place("Namuna Nagar", demo.CENTRE)
            radar.start({"place": "Namuna Nagar", "kinds": ["medical", "hospital"], "radius": 5})
            radar.sweep.join(30)
            halfway = radar.state()
            self.assertEqual(halfway["scan"]["state"], "stopped")
            self.assertGreater(halfway["scan"]["left"], 0)
            radar.store.close()
            radar = server.Radar(folder, search=search, is_demo=True)          # the next day
            radar.resume()
            radar.sweep.join(30)
            done = radar.state()
            self.assertEqual((done["scan"]["state"], done["scan"]["left"], len(done["scans"])), ("done", 0, 1))
            self.assertGreater(len(done["shops"]), 80)
            self.assertRaises(ValueError, radar.resume)
            radar.store.close()

    def test_excel_file(self):
        reply, data = self.ask("GET", "/api/export.csv")
        lines = data.decode("utf-8-sig").splitlines()
        self.assertGreater(len(lines), 80)
        self.assertIn("attachment", reply.getheader("Content-Disposition"))
        self.assertEqual(export.cell("=HYPERLINK(1)"), "'=HYPERLINK(1)")

    def test_todays_list(self):
        self.assertEqual(len(json.loads(self.ask("GET", "/api/today?size=5")[1])), 5)


if __name__ == "__main__":
    unittest.main()
