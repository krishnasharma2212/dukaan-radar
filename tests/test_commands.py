"""The same work from the terminal."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from radar import __main__ as cli
from radar import clients, demo, gmaps, publish, scan, store

SAMPLE = Path(__file__).resolve().parent.parent / "sample"


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.books = []
        real = store.Store

        def remembered(*args):
            self.books.append(real(*args))
            return self.books[-1]
        for target, name, value in ((store, "DATA", self.folder), (clients, "DATA", self.folder), (scan, "PAUSE", (0, 0)),
                                    (gmaps, "search", demo.make_search(demo.town(60))), (store, "Store", remembered)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(lambda: [book.close() for book in self.books])

    def run_it(self, *words):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cli.main(list(words))
        return code, out.getvalue()

    def test_scan_to_excel(self):
        file = self.folder / "list.csv"
        code, said = self.run_it("scan", "26.4499, 80.3319", "--radius", "5", "--kind", "all", "--out", str(file))
        self.assertEqual(code, 0, said)
        rows = file.read_bytes().decode("utf-8-sig").split("\r\n")
        self.assertGreater(len(rows), 50)
        self.assertTrue(rows[0].startswith("Naam,Type,Phone"))
        self.assertIn("ki website Google Maps par nahi hai", said)

    def test_scan_says_what_is_wrong(self):
        self.assertEqual(self.run_it("scan", "26.4499, 80.3319", "--radius", "50")[0], 1)
        with mock.patch.object(gmaps, "search", side_effect=gmaps.Blocked("HTTP 429")):
            code, said = self.run_it("scan", "26.4499, 80.3319")
        self.assertEqual(code, 1)
        self.assertIn("blocked", said)

    def test_weekly_work(self):
        book = clients.Clients(self.folder)
        name = book.save(demo.CLIENT)["slug"]
        self.assertIn("stock kabhi nahi daala", self.run_it("due")[1])
        with mock.patch.object(publish, "publish", return_value="https://namuna.pages.dev"):
            code, said = self.run_it("stock", name, str(SAMPLE / "stock.csv"), "--publish")
        self.assertEqual(code, 0, said)
        self.assertIn("Live: https://namuna.pages.dev", said)
        self.assertIn("Is hafte ka kaam poora", self.run_it("due")[1])
        self.run_it("stock", name, str(SAMPLE / "hospital-price-list.csv"))
        self.assertIn("live karna baaki", self.run_it("due")[1])
        self.assertEqual(self.run_it("stock", "koi-nahi", str(SAMPLE / "stock.csv"))[0], 1)

    def test_help(self):
        self.assertIn("scan", self.run_it("help")[1])


if __name__ == "__main__":
    unittest.main()
