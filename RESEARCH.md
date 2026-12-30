# Research: why it works the way it does (30 December 2026)

Measurements were made with this code on 30 December 2026. Sources are at the end.

## 1. Searching a city properly

Google Maps stops a search after a few pages, wherever you are. One search for "medical store" in a city gives you the
famous ones and hides the rest, and the rest are exactly the shops without a website.

So the radar works in squares (`radar/scan.py`):

- It starts with one square over the whole circle and reads up to 3 pages of 20.
- If the third page is still full of shops inside that square, the square is cut in four and each quarter is searched
  again, down to 0.7 km. A market gets searched finely; fields cost one request.
- "medical store" and "pharmacy" are both searched. Each finds shops the other misses.
- The same shop listed twice (same phone or same name within 150 m) counts once.

| Place | Radius | Time | Requests | Found | No website on Google Maps | Of those, with a phone |
|---|---|---|---|---|---|---|
| Rampur, UP: medical stores | 5 km | 2 min 10 s | 43 | 236 | 233 | 142 |
| Rampur, UP: hospitals | 5 km | 58 s | 20 | 89 | 83 | 37 |

A second run for medical stores, being filmed at the same time, took 2 min 27 s and gave the same 236 and 233.

Chains (Apollo, MedPlus, Davaindia and so on) and government places are left out of these numbers: a head office runs
their website. The numbers are what Google Maps lists on that day, not a census. UP's own licence portal counts far more.

Typing "Rampur" first pointed 16 km away, at the middle of Rampur *district*. Towns are now preferred over districts, and
when only a district is found, the radar moves to the middle of the shops it sees.

## 2. The request

The Maps page fills its list from `/search?tbm=map`. The `pb` parameter describes the wanted fields; one captured from a
normal search is in `radar/pb_template.txt` with the session ids replaced by zeros. The radar swaps in its own point, span
and page number, and says who it is (`dukaan-radar/1.0.0`). No browser is needed, one page takes 1 to 3 seconds.

Google's terms don't allow automated collection, so the radar stays small: one request at a time, a pause of 1.2 to 2.4
seconds, at most 500 in one sitting, and it stops at the first refusal instead of working around it.

**OpenStreetMap** is the source you may reuse freely, and it's built in. For now it is thin: within 2 km of
Hazratganj in Lucknow it had 22 places, 2 of them pharmacies, and no phone numbers. Google Maps lists more than 160
medical stores there. Adding shops there helps everyone.

## 3. What counts as a website

`radar/classify.py` looks at the address itself. Instagram, Facebook and YouTube are social pages. wa.me, Linktree and
short links are links. JustDial, Practo and IndiaMART pages are directories. None of them can show a licence, a pharmacist
and a weekly stock, so the shop still needs a website. The map shows them amber, not red, because the owner already cares.

## 4. Fifteen shops, on foot

Telecom rules decide this one. A normal 10-digit number may not be used for promotional calls. Since February 2025 five
complaints in ten days start action against the number: outgoing calls barred for 15 days the first time, all of that
person's numbers cut for a year if it happens again. A list of 233 phone numbers invites exactly that.

So "Aaj ki list" (`radar/today.py`) picks the densest patch of unvisited shops within 0.9 km and puts 15 of them in walking
order. The calling text is short, asks for a visit, and warns before the hundredth call.

## 5. Hosting

| | Free for a shop's website? | Limits that matter here |
|---|---|---|
| **Cloudflare Pages** | yes | 100 projects per account, 500 deploys a month, unlimited visits, drag and drop |
| Netlify Free | yes | 300 credits a month for everything together |
| GitHub Pages | no: not for running a business | |

100 shops updated once a week is about 433 deploys a month, so one free account is enough for 100 clients.

`publish.py` runs Cloudflare's own `wrangler`, pinned to 4.172.1. The newest version asks for Node.js 22.19; this one runs
on 22.12. Tested here: the generated folder in Cloudflare's local runtime (`wrangler pages dev`), with the headers file
applied. Not tested here: a public deployment from this repo. If something differs for you, drag and drop always works.

## 6. The website

One HTML file with the stock inside it, no server, no tracking, no outside fonts. A shop's page has to open on a cheap
phone at the counter. Search runs on the phone itself.

- Hindi first, English with one tap.
- For a hospital pharmacy, the price list uses the order's own five columns in the order's own sequence.
- For a normal shop, PTR (what the shop paid) is never put in the page, even if it's in the uploaded file.
- "Hide the quantity" removes the numbers from the page, not only from the screen.
- The footer says that the shop provides the information and that it isn't a government website.

## 7. The QR

Own encoder (`radar/qr.py`), error correction level Q: about a quarter of the code can be scratched or reflect light and it
still reads. It prints 100 mm wide. `tools/check_qr.py` reads every size back with OpenCV.

## 8. What the market charges

On 29 December 2026 a ready-made website for this order cost from ₹499 a **year**, with the stock uploaded by the shop
itself. That's why docs/3-BECHNA.md sells the weekly work, not the website.

## Sources

- The order: FSDA UP, 1 October 2026, no. FSDA/आ0कै0/2026-27/838, read as a scan at <https://dawaiqr.com/fsda-order>
- Number of stores in UP: <https://www.etvbharat.com/en/state/uttar-pradesh-mandates-hospital-pharmacies-to-display-rate-list-chemists-raise-concerns-enn26103004117>
- Notices, Rampur: <https://www.amarujala.com/uttar-pradesh/rampur/notices-issued-to-32-medical-store-operators-for-failing-to-display-qr-codes-rampur-news-c-282-1-rmp1027-187533-2026-12-22>
- Promotional calls: <https://www.pib.gov.in/PressReleasePage.aspx?PRID=2102413>
- Cloudflare Pages limits: <https://developers.cloudflare.com/pages/platform/limits/>, upload: <https://developers.cloudflare.com/pages/get-started/direct-upload/>
- GitHub Pages: <https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits>
- Netlify: <https://www.netlify.com/pricing>
- Map tiles: <https://operations.osmfoundation.org/policies/tiles/>, place search: <https://operations.osmfoundation.org/policies/nominatim/>
- Price: <https://chemistsite.com/en/up-fsda-pharmacy-website-rule/>
- QR code standard: ISO/IEC 18004
