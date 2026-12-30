"""Reads the stock file a medical store already has: CSV or Excel from Marg, Busy, Tally, RetailGraph...

Nobody has to rename columns. The header row is found by itself (these files often start with the
shop's name and address), and "Item Name", "PRODUCT" and "दवा" all mean the same thing.
"""

import csv
import io
import re
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree

FIELDS = {
    "brand": ("medicine", "medicine name", "item", "item name", "itemname", "product", "product name", "brand",
              "brand name", "drug", "drug name", "particulars", "description", "item description", "dawai",
              "dawa", "dawai ka naam", "name", "name of medicine", "दवा", "दवाई", "दवा का नाम", "दवाई का नाम"),
    "generic": ("generic", "generic name", "generic drug name", "salt", "salt name", "composition", "molecule",
                "content", "contents", "साल्ट"),
    "maker": ("manufacturer", "manufacturer name", "mfg", "mfr", "mfg name", "mfg by", "company", "company name",
              "marketed by", "mkt by", "make", "कंपनी"),
    "pack": ("pack", "packing", "pack size", "unit", "uom", "पैक"),
    "qty": ("qty", "quantity", "stock", "stock qty", "closing stock", "closing", "closing qty", "cl stock",
            "cl stk", "stk", "cl qty", "balance", "bal", "bal qty", "available", "available qty", "current stock", "on hand",
            "मात्रा", "स्टॉक"),
    "mrp": ("mrp", "mrp rs", "max retail price"),
    "ptr": ("ptr", "price to retail", "price to retailer", "price to retail hospital", "purchase rate",
            "pur rate", "p rate", "purchase price", "cost", "cost price"),
    "ptc": ("ptc", "price to consumer", "sale rate", "s rate", "selling price", "sale price", "selling rate"),
}
NUMBERS = ("qty", "mrp", "ptr", "ptc")
MAX_BYTES = 15 * 1024 * 1024
MAX_ITEMS = 20000


class StockError(ValueError):
    """Something the user can fix, said in words they can act on."""


# ------------------------------------------------------------------ files -> rows


def _csv_rows(data):
    for encoding in (("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1")):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise StockError("Is file ki likhawat padhi nahi gayi. Excel mein kholo aur CSV UTF-8 mein save karo.")
    lines = [line for line in text.splitlines() if line.strip()][:40]
    mark = max("\t;|,", key=lambda m: sum(line.count(m) for line in lines))
    return [row for row in csv.reader(io.StringIO(text), delimiter=mark)]


def _column(ref):
    n = 0
    for letter in re.match(r"[A-Z]*", ref or "").group():
        n = n * 26 + ord(letter) - 64
    return n - 1


def _xlsx_rows(data):
    """The sheet with the most rows. Only the standard library: an .xlsx is a zip of XML files."""
    main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            if sum(f.file_size for f in book.infolist()) > 20 * MAX_BYTES:
                raise StockError("File bahut badi hai.")
            words = []
            if "xl/sharedStrings.xml" in book.namelist():
                for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml")).iter(main + "si"):
                    words.append("".join(t.text or "" for t in item.iter(main + "t")))
            best = []
            for name in sorted(n for n in book.namelist() if re.match(r"xl/worksheets/[^/]+\.xml$", n)):
                rows = []
                for line in ElementTree.fromstring(book.read(name)).iter(main + "row"):
                    row = []
                    for i, box in enumerate(line.iter(main + "c")):
                        at = _column(box.get("r"))
                        at = at if at >= 0 else i
                        row += [""] * (at + 1 - len(row))
                        if box.get("t") == "inlineStr":
                            row[at] = "".join(t.text or "" for t in box.iter(main + "t"))
                        else:
                            value = box.findtext(main + "v") or ""
                            row[at] = words[int(value)] if box.get("t") == "s" and value else value
                    rows.append(row)
                best = max(best, rows, key=len)
            return best
    except (zipfile.BadZipFile, KeyError, IndexError, ValueError, ElementTree.ParseError) as e:
        if isinstance(e, StockError):
            raise
        raise StockError("Excel file kharab hai ya password lagi hai. Excel mein kholkar CSV save karo.") from e


class _Table(HTMLParser):
    """Many billing programs save a web page and call it .xls."""

    def __init__(self):
        super().__init__()
        self.rows, self.inside = [], False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th") and self.rows:
            self.rows[-1].append("")
            self.inside = True

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.inside = False

    def handle_data(self, text):
        if self.inside and self.rows and self.rows[-1]:
            self.rows[-1][-1] += text


def rows_of(data):
    if not data:
        raise StockError("File khaali hai.")
    if len(data) > MAX_BYTES:
        raise StockError("File 15 MB se badi hai.")
    if data[:4] == b"PK\x03\x04":
        return _xlsx_rows(data)
    if data[:4] == b"\xd0\xcf\x11\xe0":
        raise StockError("Ye purani .xls file hai. Excel mein kholo, Save As dabao, .xlsx ya CSV chuno, phir daalo.")
    if data[:5] == b"%PDF-":
        raise StockError("PDF nahi chalegi. Billing software se Excel ya CSV nikalo.")
    if re.search(rb"<(html|table|tr)\b", data[:4000], re.I):
        page = _Table()
        page.feed(data.decode("utf-8", "replace"))
        return page.rows
    return _csv_rows(data)


# ------------------------------------------------------------------ rows -> stock


def _plain(text):
    return " ".join(re.sub(r"[^\w\u0900-\u097f]+", " ", str(text).lower()).split())


KNOWN = {field: {name.replace(" ", "") for name in names} for field, names in FIELDS.items()}


def _headers(row):
    """{'brand': 2, 'qty': 5} for the columns this row names. "M.R.P." and "MRP" are the same."""
    found = {}
    for at, title in enumerate(row):
        title = _plain(title).replace(" ", "")
        for field, names in KNOWN.items():
            if field not in found and title in names:
                found[field] = at
                break
    return found


def number(text):
    m = re.search(r"-?\d+(?:\.\d+)?", str(text).replace(",", ""))
    return float(m.group()) if m else None


def _tidy(value):
    return None if value is None else int(value) if value == int(value) else round(value, 2)


def read(data):
    """{'items': [...], 'columns': [...], 'empty': n} from the bytes of a stock file."""
    rows = [[str(x).strip() for x in row] for row in rows_of(data)]
    rows = [row for row in rows if any(row)]
    if not rows:
        raise StockError("File mein koi line nahi mili.")
    top = max(range(min(25, len(rows))), key=lambda i: (len(_headers(rows[i])), -i))
    columns = _headers(rows[top])
    if "brand" not in columns:
        if max(len(row) for row in rows) > 1:
            raise StockError("Dawai ke naam wala column nahi mila. Pehli line mein ye likho: "
                             "Medicine, Company, Qty, MRP. File mein abhi hai: "
                             + ", ".join(x for x in rows[top] if x)[:120])
        columns, top = {"brand": 0}, -1                  # a plain list of names is fine too

    items, empty = {}, 0
    for row in rows[top + 1:]:
        def take(field):
            at = columns.get(field)
            return row[at] if at is not None and at < len(row) else ""
        brand = " ".join(take("brand").split())
        if not brand or _plain(brand) in ("total", "grand total") or _headers(row) == columns:
            continue
        item = {f: number(take(f)) if f in NUMBERS else " ".join(take(f).split()) for f in columns}
        item["brand"] = brand
        if "qty" in columns and (item["qty"] or 0) <= 0:
            empty += 1
            continue
        key = tuple((item.get(f) or "").lower() for f in ("brand", "pack", "maker"))
        if key in items:                                 # same medicine, another batch
            if "qty" in columns:
                items[key]["qty"] += item["qty"]
            for price in ("mrp", "ptr", "ptc"):
                if item.get(price):
                    items[key][price] = max(items[key].get(price) or 0, item[price])
        else:
            items[key] = item
    if not items:
        raise StockError("Ek bhi dawai stock mein nahi mili. Qty wala column dekho.")
    if len(items) > MAX_ITEMS:
        raise StockError(f"{len(items)} dawaiyan bahut zyada hain (limit {MAX_ITEMS}).")
    listed = sorted(items.values(), key=lambda i: i["brand"].lower())
    for item in listed:
        for field in NUMBERS:
            if field in item:
                item[field] = _tidy(item[field])
    return {"items": listed, "columns": [f for f in FIELDS if f in columns], "empty": empty}
