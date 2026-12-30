"""python -m radar            opens the app
python -m radar scan "Rampur, UP" --radius 5 --out rampur.csv
python -m radar help         everything else"""

import argparse
import shutil
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

from . import __version__, classify, clients, demo, export, geo, gmaps, osm, publish, scan, server, store

def app(args):
    if args.demo:
        folder = Path(tempfile.mkdtemp(prefix="dukaan-radar-demo-"))
        radar = server.Radar(folder, search=demo.make_search(), is_demo=True)
        radar.store.place("Namuna Nagar", demo.CENTRE)
        demo.fill(radar.clients)
    else:
        radar = server.Radar()
    web = server.make(radar, args.port)
    address = f"http://127.0.0.1:{web.server_address[1]}"
    print(f"\n  Dukaan Radar {__version__} chal raha hai:  {address}")
    print("  Ye window khuli rehne do. Band karne ke liye Ctrl + C.\n", flush=True)
    if not args.quiet:
        threading.Timer(0.6, webbrowser.open, [address]).start()
    try:
        web.serve_forever()
    except KeyboardInterrupt:
        print("\n  Band ho gaya. Aapki list data/ folder mein save hai.")
    finally:
        radar.stop()
        if args.demo:
            radar.store.close()
            shutil.rmtree(folder, ignore_errors=True)


def scan_now(args):
    if args.radius <= 0 or args.radius > 10:
        raise ValueError("Radius 0 se 10 km ke beech rakho. Bade sheher ko 2-3 hisson mein karo.")
    kinds = list(classify.KINDS) if args.kind == "all" else [args.kind]
    place = geo.find_place(args.place)
    shops, book = [], store.Store()
    number = book.new_scan(place, args.radius, kinds, args.source)
    print(f"{place['label']}: {args.radius:g} km, {' + '.join(classify.KINDS[k]['label'] for k in kinds)}")

    def hear(kind, data):
        if kind == "shop":
            shops.append(book.add_shop(data, number))
        elif kind == "progress":
            print(f"\r  {data['found']} mile, {data['done']}/{data['total']} hisse dekhe ", end="", flush=True)
        elif kind == "moved":
            book.save_scan(number, lat=data["lat"], lng=data["lng"])
    search = osm.as_search(kinds, place, args.radius) if args.source == "osm" else gmaps.search
    sweep = scan.Sweep(place, kinds, args.radius, hear, search=search)
    sweep.start()
    try:
        while sweep.is_alive():
            sweep.join(0.2)
    except KeyboardInterrupt:
        sweep.stop()
        sweep.join(60)
    book.save_scan(number, state=sweep.state, requests=sweep.requests, seconds=sweep.seconds, cells=sweep.cells)
    open_shops = [s for s in shops if not s["skip"]]
    without = [s for s in open_shops if classify.needs_website(s)]
    where = "OpenStreetMap" if args.source == "osm" else "Google Maps"
    print(f"\r  {len(open_shops)} mile, {sweep.seconds} second mein. {len(without)} ki website {where} par nahi hai, "
          f"unme se {sum(bool(s['phone']) for s in without)} ka phone number hai.   ")
    if len(shops) > len(open_shops):
        print(f"  {len(shops) - len(open_shops)} chain ya sarkari jagah alag rakhi (website head office dekhta hai).")
    if sweep.state != "done":
        print(f"  Scan poora nahi hua ({sweep.state}). Baaki hissa app mein 'Aage badhao' se hoga.")
    if args.out:
        Path(args.out).write_bytes(export.to_csv(shops).encode("utf-8"))
        print(f"  List: {args.out}")
    return 0 if sweep.state == "done" else 1


def due(_):
    todo = [c for c in clients.Clients().all() if c["due"] or c["waiting"]]
    if not todo:
        print("Is hafte ka kaam poora. Sabka stock 7 din se naya hai.")
    for c in todo:
        why = ("stock kabhi nahi daala" if c["stock_age"] is None else "naya stock live karna baaki" if c["waiting"]
               and not c["due"] else f"stock {c['stock_age']} din purana")
        print(f"  {c['slug']:<42} {why}")
    return 0


def new_stock(args):
    book = clients.Clients()
    result = book.set_stock(args.client, Path(args.file).read_bytes())
    print(f"{result['items']} dawaiyan. {result['empty']} khatam thi, isliye chhodi.")
    if args.publish:
        shop = book.load(args.client)
        url = shop.get("url") or ""
        sent = publish.publish(book.build(args.client), shop.get("project") or args.client)
        book.published(args.client, url or sent)
        print("Live:", url or sent)
    return 0


def doctor(_):
    """What works on this computer and what doesn't, with the fix."""
    def line(name, good, fix=""):
        print(f"  {'OK  ' if good else 'NAHI'} {name}" + ("" if good else f"\n        {fix}"))
        return good
    fine = line(f"Python {sys.version.split()[0]}", sys.version_info >= (3, 9), "Python 3.9 ya naya chahiye: python.org")
    try:
        fine &= line("Google Maps list", gmaps.works(), "Google ne format badla. Naya version download karo.")
    except gmaps.Blocked:
        fine &= line("Google Maps list", False, "Google ne abhi roka hai. 1-2 ghante baad chalao.")
    except (gmaps.Changed, gmaps.Offline) as e:
        fine &= line("Google Maps list", False, f"{e}. Internet dekho, phir naya version download karo.")
    try:
        line("Jagah dhoondna", bool(geo.find_place("Lucknow")))
    except geo.PlaceNotFound as e:
        fine &= line("Jagah dhoondna", False, str(e))
    line("Node.js 22.12+ (sirf ek click mein live karne ke liye)", publish.node_is_ready(),
         "Zaroori nahi: site.zip Cloudflare par khud bhi daal sakte ho. Ek click chahiye toh nodejs.org se LTS.")
    return 0 if fine else 1


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):              # Hindi in an old Windows terminal
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    top = argparse.ArgumentParser(prog="python -m radar", description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--version", action="version", version=__version__)
    sub = top.add_subparsers(dest="command")

    def command(name, run, about):
        p = sub.add_parser(name, help=about)
        p.set_defaults(run=run)
        return p

    p = command("app", app, "app kholo (yahi default hai)")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--quiet", action="store_true", help="browser apne aap mat kholo")
    p.add_argument("--demo", action="store_true", help="banawati sheher, bina internet ke")
    p = command("scan", scan_now, "terminal se scan karo")
    p.add_argument("place", help='"Rampur, UP", pincode, ya "28.80, 79.02"')
    p.add_argument("--kind", choices=[*classify.KINDS, "all"], default="medical")
    p.add_argument("--radius", type=float, default=3, help="km (default 3)")
    p.add_argument("--source", choices=["google", "osm"], default="google")
    p.add_argument("--out", help="CSV file")
    command("due", due, "is hafte kiska stock badalna hai")
    p = command("stock", new_stock, "client ka naya stock daalo")
    p.add_argument("client", help="jaise gupta-medical-rampur ('due' mein dikhta hai)")
    p.add_argument("file", help="CSV ya Excel")
    p.add_argument("--publish", action="store_true", help="saath mein live bhi karo")
    command("doctor", doctor, "sab theek chal raha hai ya nahi")
    command("help", lambda _: top.print_help() or 0, "ye list")

    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or (argv[0].startswith("--") and argv[0] not in ("--help", "--version")):
        argv.insert(0, "app")
    args = top.parse_args(argv)
    try:
        return args.run(args) or 0
    except (ValueError, OSError, geo.PlaceNotFound, publish.PublishError, gmaps.Blocked, gmaps.Changed,
            gmaps.Offline) as e:
        print(f"  {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
