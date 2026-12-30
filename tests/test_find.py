"""Finding shops: reading Google's reply, sorting real websites from links, and the sweep itself."""

import json
import unittest

from radar import classify, demo, geo, gmaps, phones, scan, today


def place(name="Namuna Medical", lat=26.45, lng=80.33, site=None, **more):
    """A place the way Google sends it: a long list where the position is the meaning."""
    p = [None] * 204
    p[11], p[39], p[14], p[78], p[13] = name, "Ward 1, Namuna Nagar", "Ward 1", more.get("id", name), ["Pharmacy"]
    p[9] = [None, None, lat, lng]
    p[4] = [None] * 7 + [4.4, 31]
    p[178] = [["00000 00001", [["00000 00001", 1], ["+91 00000 00001", 2]]]]
    if site:
        p[7] = [site, "example.com"]
    return p


def reply(*places):
    data = [None] * 65
    data[64] = [[None, p] for p in places]
    return ")]}'\n" + json.dumps(data)


class GoogleReply(unittest.TestCase):
    def test_reads_a_place(self):
        shop, = gmaps.parse(reply(place()))
        self.assertEqual((shop["name"], shop["lat"], shop["lng"]), ("Namuna Medical", 26.45, 80.33))
        self.assertEqual((shop["phone"], shop["rating"], shop["reviews"]), ("+91 00000 00001", 4.4, 31))

    def test_unwraps_the_website(self):
        wrapped = "/url?q=https://namuna.example.com/%3Fa%3D1&opi=79508299&sa=U&ved=0"
        self.assertEqual(gmaps.parse(reply(place(site=wrapped)))[0]["website"], "https://namuna.example.com/?a=1")
        self.assertEqual(gmaps.unwrap("https://plain.example.com/"), "https://plain.example.com/")
        self.assertIsNone(gmaps.unwrap(None))

    def test_empty_page_is_not_an_error_but_a_strange_page_is(self):
        self.assertEqual(gmaps.parse(")]}'\n[]"), [])
        self.assertRaises(gmaps.Changed, gmaps.parse, "<html>hello</html>")

    def test_puts_our_point_into_the_template(self):
        pb = gmaps.build_pb(26.4499, 80.3319, 2500, 40)
        self.assertIn("!1d2500.0!2d80.331900!3d26.449900", pb)
        self.assertIn("!7i20!8i40", pb)
        first_page = gmaps.build_pb(26.4499, 80.3319, 2500, 40, "!4m8!1m3!1d1.0!2d2.0!3d3.0!7i20!10b1")
        self.assertIn("!7i20!8i40!10b1", first_page)


class Websites(unittest.TestCase):
    def test_what_counts_as_a_website(self):
        for url, kind in {
            None: "none", "": "none", "no": "none", "https://www.gupta.in/": "site", "gupta.co.in": "site",
            "https://www.instagram.com/x": "social", "https://m.facebook.com/x": "social", "https://wa.me/91": "links",
            "https://api.whatsapp.com/send": "links", "https://www.justdial.com/x": "directory",
            "https://notinstagram.com": "site", "https://rampur.davaindia.com": "site",
        }.items():
            self.assertEqual(classify.web_kind(url), kind, url)

    def test_chains_and_government_are_skipped(self):
        self.assertEqual(classify.skip_reason({"name": "Apollo Pharmacy Civil Lines"}), "chain")
        self.assertEqual(classify.skip_reason({"name": "X", "website": "https://rampur.davaindia.com/"}), "chain")
        self.assertEqual(classify.skip_reason({"name": "Govt District Hospital"}), "sarkari")
        self.assertIsNone(classify.skip_reason({"name": "Namuna Medical Store"}))

    def test_medical_or_hospital(self):
        both = ("medical", "hospital")
        for name, category, kind in (
            ("Namuna Medicos", "Store", "medical"), ("City Hospital", "Hospital", "hospital"),
            ("City Hospital Medical Store", "Pharmacy", "medical"), ("Namuna Book Depot", "Book store", None),
            ("नमूना मेडिकल", "Store", "medical"),
        ):
            self.assertEqual(classify.kind_of({"name": name, "categories": [category]}, both), kind, name)
        self.assertIsNone(classify.kind_of({"name": "City Hospital", "categories": ["Hospital"]}, ("medical",)))

    def test_no_website_and_a_phone_comes_first(self):
        poor = classify.score({"web_kind": "none", "phone": "1", "reviews": 80, "rating": 4.5})
        rich = classify.score({"web_kind": "site", "phone": "1", "reviews": 80, "rating": 4.5})
        self.assertGreater(poor, rich)
        self.assertEqual(classify.score({"web_kind": "none", "skip": "chain"}), 0)


class Places(unittest.TestCase):
    def test_typed_coordinates_and_links_need_no_internet(self):
        self.assertEqual(geo.find_place("28.80, 79.02")["lat"], 28.80)
        self.assertEqual(geo.coords_in("https://www.google.com/maps/@26.8467,80.9462,14z"), (26.8467, 80.9462))
        self.assertIsNone(geo.coords_in("Rampur 244901"))
        self.assertRaises(geo.PlaceNotFound, geo.find_place, "  ")

    def test_distance(self):
        self.assertAlmostEqual(geo.km(26.85, 80.95, 28.61, 77.21), 417, delta=4)     # Lucknow to Delhi
        lat, lng = geo.shift(26.85, 80.95, 3, 4)
        self.assertAlmostEqual(geo.km(26.85, 80.95, lat, lng), 5, delta=0.03)

    def test_phone_numbers(self):
        self.assertEqual(phones.show("+91 98765 43210"), "98765 43210")
        self.assertEqual(phones.dial("098765 43210"), "+919876543210")
        self.assertEqual(phones.whatsapp("0595 123 4567"), "")
        self.assertEqual(phones.show("0595 123 4567"), "05951234567")


class Sweep(unittest.TestCase):
    def sweep(self, search, radius=5, **more):
        heard = {"shop": [], "end": [], "cell": [], "progress": [], "moved": []}
        s = scan.Sweep(more.pop("place", demo.CENTRE), more.pop("kinds", ["medical", "hospital"]), radius,
                       lambda kind, data: heard[kind].append(data), search=search, pause=(0, 0), **more)
        s.run()
        return s, heard

    def test_finds_every_shop_in_a_crowded_town(self):
        town = demo.town(400)
        s, heard = self.sweep(demo.make_search(town))
        inside = {x["id"] for x in town if geo.km(26.4499, 80.3319, x["lat"], x["lng"]) <= 5}
        self.assertEqual(s.state, "done")
        self.assertGreaterEqual(len({x["id"] for x in heard["shop"]}) / len(inside), 0.97)
        self.assertEqual(len(heard["shop"]), len({x["id"] for x in heard["shop"]}))

    def test_keeps_to_the_circle(self):
        _, heard = self.sweep(demo.make_search(), radius=1)
        self.assertTrue(heard["shop"])
        self.assertTrue(all(x["km"] <= 1 for x in heard["shop"]))

    def test_same_shop_listed_twice_is_one_shop(self):
        def search(query, lat, lng, span, offset=0):
            twins = [place(id="a"), place(id="b", lat=26.4501), place("Doosri Pharmacy", id="c", lat=26.46)]
            twins[2][178] = None
            return gmaps.parse(reply(*twins)) if not offset else []
        _, heard = self.sweep(search, kinds=["medical"])
        self.assertEqual([x["id"] for x in heard["shop"]], ["a", "c"])

    def test_stops_when_blocked_and_continues_later(self):
        inner, calls = demo.make_search(), []

        def search(*args):
            calls.append(args)
            if len(calls) == 6:
                raise gmaps.Blocked("HTTP 429")
            return inner(*args)
        s, heard = self.sweep(search)
        self.assertEqual((s.state, len(calls)), ("blocked", 6))
        self.assertGreater(heard["end"][0]["left"], 0)
        again, more = self.sweep(inner, cells=s.cells)
        self.assertEqual(again.state, "done")
        self.assertGreater(len(heard["shop"]) + len(more["shop"]), 200)

    def test_has_a_limit_for_one_sitting(self):
        s, _ = self.sweep(demo.make_search(), max_requests=5)
        self.assertEqual(s.state, "paused")
        self.assertLess(s.requests, 5 + scan.PAGES)                         # it finishes the cell it is in

    def test_a_district_is_moved_to_where_the_shops_are(self):
        rough = {"label": "Namuna", "lat": 26.6, "lng": 80.5, "rough": True}
        town = demo.town()
        _, heard = self.sweep(lambda q, lat, lng, span, offset=0: demo.make_search(town)(
            q, *((26.4499, 80.3319) if " in " in q else (lat, lng)), span, offset), place=rough)
        self.assertLess(geo.km(heard["moved"][0]["lat"], heard["moved"][0]["lng"], 26.4499, 80.3319), 3)


class Today(unittest.TestCase):
    def test_fifteen_unvisited_shops_close_together(self):
        shops = [dict(s, status="new", web_kind="none", skip=None, score=60 - n % 20) for n, s in enumerate(demo.town())]
        shops[0]["status"] = "no"
        chosen = today.todays_list(shops)
        self.assertEqual(len(chosen), 15)
        self.assertNotIn(shops[0]["id"], [s["id"] for s in chosen])
        far = max(geo.km(a["lat"], a["lng"], b["lat"], b["lng"]) for a in chosen for b in chosen)
        self.assertLessEqual(far, 2 * today.WALK_KM + 0.01)
        self.assertEqual(today.todays_list([]), [])


if __name__ == "__main__":
    unittest.main()
