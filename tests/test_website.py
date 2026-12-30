"""The website, the stock file and the QR poster."""

import io
import json
import re
import tempfile
import threading
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from radar import clients, demo, publish, qr, site, stock

SAMPLE = Path(__file__).resolve().parent.parent / "sample"


def xlsx(rows):
    """The smallest real Excel file with these rows."""
    words = [str(x) for row in rows for x in row]
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    body, n = "", 0
    for r, row in enumerate(rows, 1):
        body += f'<row r="{r}">'
        for c, _ in enumerate(row):
            body += f'<c r="{chr(65 + c)}{r}" t="s"><v>{n}</v></c>'
            n += 1
        body += "</row>"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(f"<si><t>{w}</t></si>" for w in words) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{body}</sheetData></worksheet>")
    return out.getvalue()


class StockFile(unittest.TestCase):
    def test_finds_the_header_under_the_shop_name(self):
        got = stock.read(b"NAMUNA MEDICAL,,,\nStock 28-12-2026,,,\nItem Name,Mfg.,Closing Stock,M.R.P.\n"
                         b"DOLO 650,MICRO,120,33.60\nDOLO 650,MICRO,30,34\nPAN 40,ALKEM,0,155\nTotal,,150,\n")
        self.assertEqual(got["items"], [{"brand": "DOLO 650", "maker": "MICRO", "qty": 150, "mrp": 34}])
        self.assertEqual(got["empty"], 1)

    def test_hindi_semicolons_excel_and_web_page_xls(self):
        self.assertEqual(stock.read("दवा;मात्रा\nपैरासिटामोल;20\n".encode("utf-8-sig"))["items"][0]["qty"], 20)
        self.assertEqual(stock.read("Item\tQty\nDolo\t5\n".encode("utf-16"))["items"][0]["brand"], "Dolo")
        self.assertEqual(stock.read(xlsx([["Product", "Qty"], ["Dolo 650", 7]]))["items"][0],
                         {"brand": "Dolo 650", "qty": 7})
        page = b"<html><table><tr><th>PRODUCT</th><th>QTY</th></tr><tr><td>A &amp; D</td><td>1,200</td></tr></table>"
        self.assertEqual(stock.read(page)["items"][0], {"brand": "A & D", "qty": 1200})

    def test_says_what_to_do_when_it_cannot_read(self):
        for data, words in ((b"", "khaali"), (b"\xd0\xcf\x11\xe0", "Save As"), (b"%PDF-1.4", "PDF"),
                            (b"a,b\n1,2\n", "Medicine, Company"), (b"Item,Qty\nX,0\n", "Qty"), (b"PK\x03\x04junk", "CSV")):
            with self.assertRaises(stock.StockError) as e:
                stock.read(data)
            self.assertIn(words, str(e.exception))


class Website(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = clients.Clients(folder.name)

    def make(self, details=demo.CLIENT, file="stock.csv", photo=True):
        name = self.book.save(details)["slug"]
        self.book.set_stock(name, (SAMPLE / file).read_bytes())
        if photo:
            self.book.set_photo(name, (SAMPLE / "pharmacist.png").read_bytes())
        return name, (self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8")

    def test_hidden_parts_really_disappear(self):
        self.assertIn("[hidden]{display:none!important}", self.make()[1])    # .find and .more set display themselves

    def data(self, page):
        return json.loads(re.search(r'id="data">(.*?)</script>', page, re.S).group(1))

    def test_shows_everything_the_order_asks_for(self):
        name, page = self.make()
        person = demo.CLIENT["pharmacist"]
        for needed in (demo.CLIENT["name"], demo.CLIENT["licences"], demo.CLIENT["holder"], demo.CLIENT["address"],
                       person["name"], person["reg_no"], 'src="photo.png"', "Dolo 650"):
            self.assertIn(needed, page)
        self.assertNotIn("{{", page)
        self.assertEqual([c["text"] for c in self.book.view(name)["checklist"] if not c["done"]],
                         ["Website ka pata aur QR counter par"])
        self.assertTrue(self.book.save({"url": "namuna.pages.dev"}, name)["ready"])

    def test_hospital_price_list_has_the_order_s_five_columns(self):
        name, page = self.make(demo.HOSPITAL, "hospital-price-list.csv")
        data = self.data(page)
        self.assertTrue(data["full"])
        self.assertEqual(data["show"][:2], ["ptr", "ptc"])
        self.assertTrue({"maker", "brand", "generic", "ptr", "ptc"} <= set(data["items"][0]))
        points = {c["text"]: c["done"] for c in self.book.view(name)["checklist"]}
        self.assertTrue(points["Price list: company, brand, generic, PTR, PTC"])
        self.book.set_stock(name, b"Brand,Company,Generic,PTR,PTC\nDolo,Micro,Paracetamol,10,\n")
        points = {c["text"]: c["done"] for c in self.book.view(name)["checklist"]}
        self.assertFalse(points["Price list: company, brand, generic, PTR, PTC"])

    def test_a_medical_store_never_shows_its_buying_price(self):
        name, _ = self.make()
        self.book.set_stock(name, b"Item,Qty,MRP,PTR\nDolo,5,30,21\n")
        page = (self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("ptr", self.data(page)["show"])
        self.assertNotIn("ptr", self.data(page)["items"][0])

    def test_hidden_quantity_is_not_in_the_page_at_all(self):
        name, _ = self.make()
        self.book.save({"hide_qty": True}, name)
        page = (self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertFalse(self.data(page)["exact"])
        self.assertNotIn("qty", self.data(page)["items"][0])

    def test_text_from_outside_stays_text(self):
        evil = '</script><img src=x onerror=alert(1)>"'
        name = self.book.save({**demo.CLIENT, "name": evil, "holder": evil})["slug"]
        self.book.set_stock(name, f"Item\n{evil}\n".encode())
        page = (self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<img src=x", page)
        self.assertEqual(self.data(page)["items"][0]["brand"], evil)

    def test_a_broken_stock_file_keeps_the_old_stock(self):
        name, page = self.make()
        self.assertRaises(stock.StockError, self.book.set_stock, name, b"%PDF-1.4")
        self.assertEqual((self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8"), page)

    def test_weekly_work_list(self):
        name, _ = self.make()
        self.assertFalse(self.book.view(name)["due"])
        shop = self.book.load(name)
        self.book._write(name, {**shop, "stock_on": (date.today() - timedelta(days=7)).isoformat()})
        self.assertTrue(self.book.view(name)["due"])

    def test_knows_when_the_website_online_is_old(self):
        name, _ = self.make()
        self.assertRaises(clients.ClientError, self.book.published, name)   # live, but where?
        self.book.published(name, "https://namuna.pages.dev")
        self.assertFalse(self.book.view(name)["waiting"])
        self.book.set_stock(name, b"Item,Qty\nDolo,5\n")                    # the same day
        self.assertTrue(self.book.view(name)["waiting"])
        self.book.published(name)
        self.assertFalse(self.book.view(name)["waiting"])
        self.book.save({"phone": "0000000001"}, name)
        self.assertTrue(self.book.view(name)["waiting"])

    def test_zip_is_the_site(self):
        name, page = self.make()
        with zipfile.ZipFile(self.book.folder(name) / "site.zip") as bundle:
            self.assertEqual(sorted(bundle.namelist()), ["_headers", "index.html", "photo.png"])
            self.assertEqual(bundle.read("index.html").decode("utf-8"), page)

    def test_names_stay_inside_the_clients_folder(self):
        for bad in ("../x", "a/b", "", "A B", ".."):
            self.assertRaises(clients.ClientError, self.book.folder, bad)

    def test_two_saves_at_once_keep_both(self):
        name, _ = self.make()
        jobs = [threading.Thread(target=self.book.save, args=({key: "badla"}, name)) for key in ("hours", "holder", "city")]
        [j.start() for j in jobs], [j.join() for j in jobs]
        shop = self.book.load(name)
        self.assertEqual([shop[k] for k in ("hours", "holder", "city")], ["badla"] * 3)

    def test_a_sample_says_it_is_a_sample(self):
        _, page = self.make()
        self.assertIn("This is not a real shop", page)
        self.assertNotIn("This is not a real shop", self.make({**demo.CLIENT, "sample": False})[1])

    def test_no_stock_yet(self):
        name = self.book.save(demo.CLIENT)["slug"]
        page = (self.book.folder(name) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn("The medicine list will be here soon", page)

    def test_two_shops_with_one_name(self):
        first, second = self.book.save(demo.CLIENT)["slug"], self.book.save(demo.CLIENT)["slug"]
        self.assertEqual(second, first + "-2")


class Poster(unittest.TestCase):
    def test_needs_an_address(self):
        self.assertRaises(ValueError, site.poster, demo.CLIENT)
        page = site.poster({**demo.CLIENT, "url": "namuna.pages.dev"})
        self.assertIn(">namuna.pages.dev<", page)
        self.assertIn(qr.svg("https://namuna.pages.dev", "Website ka QR code"), page)

    def test_only_real_addresses(self):
        self.assertEqual(site.web_address("namuna.in/"), "https://namuna.in")
        for bad in ("", "namuna", "javascript:alert(1)", 'https://a.in/"><b>'):
            self.assertEqual(site.web_address(bad), "", bad)

    def test_qr_against_a_known_code(self):
        """Fixed parts, format bits and size of a version 3 code; the full read-back is in tools/check_qr.py."""
        grid = qr.matrix("https://namuna.pages.dev")
        self.assertEqual(len(grid), 29)
        finder = ["1111111", "1000001", "1011101", "1011101", "1011101", "1000001", "1111111"]
        for top, left in ((0, 0), (0, 22), (22, 0)):
            self.assertEqual(["".join("01"[x] for x in grid[top + r][left:left + 7]) for r in range(7)], finder)
        first = "".join("01"[grid[r][c]] for r, c in qr._format_squares(29)[0])
        second = "".join("01"[grid[r][c]] for r, c in qr._format_squares(29)[1])
        self.assertEqual(first, second)
        self.assertEqual((int(first, 2) ^ 0x5412) >> 13, 0b11)              # error correction level Q
        self.assertRaises(ValueError, qr.matrix, "x" * 152)

    def test_reed_solomon_against_the_standard_s_example(self):
        data = [16, 32, 12, 86, 97, 128, 236, 17, 236, 17, 236, 17, 236, 17, 236, 17]     # ISO 18004, annex I
        self.assertEqual(qr.check_bytes(data, 10), [165, 36, 212, 193, 237, 54, 199, 135, 44, 85])


class Publish(unittest.TestCase):
    def run_with(self, *answers):
        with mock.patch.object(publish, "_wrangler", side_effect=answers) as tool:
            return publish.publish("site", "Namuna Medical"), tool

    def test_first_time_and_every_week_after(self):
        made = (0, "Successfully created the 'namuna-medical' project. It will be available at "
                   "https://namuna-medical-4xz.pages.dev/ once you create your first deployment.")
        sent = (0, "Deployment complete! Take a peek over at https://1a2b3c4d.namuna-medical-4xz.pages.dev")
        url, tool = self.run_with(made, sent)
        self.assertEqual(url, "https://namuna-medical-4xz.pages.dev")
        self.assertIn("namuna-medical", tool.call_args_list[1].args)
        again = (1, "A project with this name already exists. Choose a different project name. [code: 8000002]")
        self.assertEqual(self.run_with(again, sent)[0], "https://namuna-medical-4xz.pages.dev")

    def test_old_node(self):
        with self.assertRaises(publish.PublishError) as e:
            self.run_with((1, "Wrangler requires at least Node.js v22.12.0. You are using v18.1.0."))
        self.assertIn("nodejs.org", str(e.exception))

    def test_says_when_you_are_not_logged_in(self):
        with self.assertRaises(publish.PublishError) as e:
            self.run_with((1, "In a non-interactive environment, it's necessary to set a CLOUDFLARE_API_TOKEN"))
        self.assertIn("login", str(e.exception))


if __name__ == "__main__":
    unittest.main()
