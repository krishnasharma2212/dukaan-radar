# Dukaan Radar: finds medical stores and hospitals without a website, makes that website, prints the counter QR

`python -m radar <cmd>` runs everything (`help` lists it; no command = the app on http://127.0.0.1:8787).
README.md = what it is, docs/ = guides for the person selling, RESEARCH.md = why each part works this way.

## When the user opens Claude Code here
- "is it working?" -> `python -m radar doctor`, then `python -m unittest`. Read docs/HELP.md before guessing.
- "new stock for X" -> `python -m radar due` shows the client names, then `python -m radar stock <name> <file> --publish`.
  Publishing puts a page on the public internet: do it only when they asked for that client.
- "Google changed the format" -> `python tools/refresh_pb.py` (see its docstring), then `doctor`. If the list is still
  empty, print one reply and fix the positions in `radar/gmaps.py:parse_place`; every position used is in that function.
- Trying things out: `python -m radar app --demo --quiet --port 8791` uses made-up shops, no internet, a temporary folder.

## Rules
- `data/` holds real shops, phone numbers and clients. Never commit it, paste from it, or use it in tests or screenshots.
  Demo data (`radar/demo.py`, `sample/`) is made up: names say Namuna / Udaharan, numbers are zeros.
- The tool never calls or messages anyone and must not learn to. No captcha solving, proxies or faked browser identity:
  when Google says stop (`gmaps.Blocked`), the scan stops and can be continued later.
- Standard library only, Python 3.9+. No build step, no framework in `radar/web/`.
- Text on screen is simple Hinglish in Latin letters, no emojis. The shop's website is Hindi and English.
- Say "Google Maps par website nahi hai", never "website nahi hai": that is all the radar can know.
- The order's points are in `site.checklist()` and docs/1-RULE.md. Change them together, and only from the order itself.

## Layout
- `radar/scan.py` the sweep (cells, pauses, resume) · `gmaps.py` one Maps search · `osm.py` the other source · `geo.py` places
- `radar/classify.py` medical or hospital, real website or not, chains, score · `today.py` the 15 for today
- `radar/clients.py` one folder per shop, builds `site/`, `site.zip`, `poster.html` · `site.py` + `templates/` the pages
- `radar/stock.py` reads CSV / Excel / the HTML that billing software calls .xls · `qr.py` the QR encoder · `publish.py` wrangler
- `radar/server.py` the local web app (this computer only) · `web/` its screen · `store.py` data/radar.sqlite
- `tests/` `python -m unittest` (about 10 s, no internet) · `tools/` for maintainers, needs extra packages
