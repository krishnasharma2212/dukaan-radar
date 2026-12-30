"""The list as a file that opens properly in Excel."""

import csv
import io

from .phones import show
from .store import STATUSES

COLUMNS = (("Naam", "name"), ("Type", "kind"), ("Phone", "phone"), ("Pata", "address"), ("Area", "area"),
           ("Website", "website"), ("Website kaisi", "web_kind"), ("Rating", "rating"), ("Reviews", "reviews"),
           ("Doori (km)", "km"), ("Score", "score"), ("Status", "status"), ("Note", "note"))


def cell(value):
    """Text starting with = + - @ would run as a formula in Excel; keep it as plain text."""
    if isinstance(value, str) and value[:1] in "=+-@\t\r" and value:
        return "'" + value
    return "" if value is None else value


def maps_link(shop):
    return f"https://www.google.com/maps/search/?api=1&query={shop['lat']:.6f},{shop['lng']:.6f}"


def to_csv(shops):
    out = io.StringIO()
    rows = csv.writer(out)
    rows.writerow([title for title, _ in COLUMNS] + ["Map"])
    for shop in shops:
        shop = dict(shop, phone=show(shop.get("phone")),
                    status=STATUSES.get(shop.get("status"), shop.get("status")))
        rows.writerow([cell(shop.get(key)) for _, key in COLUMNS] + [maps_link(shop)])
    return "\ufeff" + out.getvalue()            # the BOM is what makes Excel read Hindi correctly
