<div align="center">

# Dukaan Radar

**Type your city. In a few minutes you see every medical store and hospital on the map,
and which ones have no website. Then make that website from the shop's own stock file,
put it online for free, and print the QR for the counter.**

[![CI](https://github.com/krishnasharma2212/dukaan-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/krishnasharma2212/dukaan-radar/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)](SETUP.md)
[![Dependencies](https://img.shields.io/badge/dependencies-none-0b6a48)](radar)
[![License](https://img.shields.io/badge/License-MIT-black)](LICENSE)

<img src="docs/media/radar.gif" width="760" alt="A map scan in progress: red plus signs appear where a shop has no website, with a running count">

<sub>Demo data. No real shop appears anywhere in this repo.</sub>

</div>

**Hindi mein:** Apna sheher likho. Radar Google Maps par medical store aur hospital dhoondta hai aur batata hai kiski
website nahi hai. Phir usi app mein us dukaan ki website banao, free mein live karo, aur counter ka QR poster print
karo. Sab aapke computer par chalta hai: koi API key nahi, koi monthly fee nahi.

## Why medical stores, why now

On 1 October 2026 the Uttar Pradesh drug department (FSDA) ordered every retail pharmacy to have its own public website
with its licence, its pharmacist and its stock, updated every week, and to show the address and a QR at the counter.
Notices have started: in Rampur 32 stores got one on 22 December
([Amar Ujala](https://www.amarujala.com/uttar-pradesh/rampur/notices-issued-to-32-medical-store-operators-for-failing-to-display-qr-codes-rampur-news-c-282-1-rmp1027-187533-2026-12-22)).
What the order says, point by point, and what is still unclear: [docs/1-RULE.md](docs/1-RULE.md).

The radar works in every Indian city. Outside UP the rule doesn't apply, so the app gives you different words there.

**Real test, 30 December 2026:** Rampur, 5 km around the centre. 236 medical stores in 2 minutes 10 seconds.
233 of them have no website on Google Maps. (A shop may have one that isn't listed there: ask before you sell.)

## How it works

```
1 find     type a city      -> Google Maps, square by square: crowded markets are searched finely, fields only once
2 sort     website or not   -> an Instagram page or WhatsApp link is not a website; chains and govt places are left out
3 go       today's 15       -> one neighbourhood in walking order, with what to say at the counter
4 make     5 short steps    -> details, pharmacist, stock file (Excel or CSV from the shop's billing software)
5 live     free hosting     -> one click to your own Cloudflare account, or drag and drop a zip
6 poster   A4 with the QR   -> print, laminate, put it at the counter
7 weekly   new stock file   -> upload it, press "Dobara live karo". This is the work the shop pays for
```

| Today's list | The website it makes | The poster |
|---|---|---|
| <img src="docs/media/today.jpg" width="430" alt="The app: map on the left, one shop with what to say on the right"> | <img src="docs/media/website.jpg" width="200" alt="A medical store's website on a phone"> | <img src="docs/media/poster.jpg" width="200" alt="A4 counter poster with a QR code"> |

## What you need

- Windows, Mac or Linux with **Python 3.9 or newer**. Nothing else to install: the app has no dependencies.
- Internet. No API key, no Google account.
- To put websites online: a free [Cloudflare](https://dash.cloudflare.com/sign-up) account.
  One-click publishing also needs Node.js 22.12 or newer; without it you drag a zip into their page.

## Quick start

**Windows:** green **Code** button above, **Download ZIP**, extract it, double-click **START.cmd**. Your browser opens.

**Mac, Linux, or with git:**

```
git clone https://github.com/krishnasharma2212/dukaan-radar
cd dukaan-radar
./start.sh --demo        # try it first with made-up shops
./start.sh               # the real thing
```

First time with Python or stuck on a Windows warning? [SETUP.md](SETUP.md).

## The guides (Hinglish)

1. [The rule](docs/1-RULE.md): aadesh mein kya likha hai, kis par lagu hai, kya abhi saaf nahi hai
2. [Website banao aur free mein host karo](docs/2-WEBSITE.md): 5 steps, har hafte ka update, apna .in domain
3. [Dukaan ko kaise becho](docs/3-BECHNA.md): kya bolna hai, kitna lena hai, 100 dukaan ka sachcha hisaab
4. [Kuch atak gaya](docs/HELP.md): har error ka matlab aur ilaaj

## Everyday commands

The app does everything. The same work from a terminal (`python -m radar` is the same as `.\START.cmd` on Windows and `./start.sh` elsewhere):

```
python -m radar                                             open the app
python -m radar scan "Rampur, UP" --radius 5 --out list.csv   scan and save an Excel-ready list
python -m radar scan "Lucknow" --kind hospital                medical | hospital | all
python -m radar due                                         whose stock is older than a week
python -m radar stock gupta-medical-rampur stock.xlsx --publish   new stock, straight to the website
python -m radar doctor                                      what works on this computer, and how to fix what doesn't
```

Everything you find or make stays in `data/` on your computer. Git ignores that folder.

## Read this before you use it

- **Go to the shop first.** TRAI doesn't allow promotional calls from a normal 10-digit number: five complaints in ten
  days are enough to have it blocked ([PIB](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2102413)). So this tool gives
  you 15 shops a day on foot and never calls or messages anyone by itself.
- **Say who you are.** You make websites. You are not from the government, and a notice is not yours to threaten with.
- **Nothing goes live without a yes** from the owner, and from the pharmacist for the photo. Copy licence numbers from
  the licence itself.
- **Google's terms don't allow automated collection from Maps.** The radar goes slowly, says what it is, and stops when
  Google says stop. Use it for your own area, don't resell the list. `OpenStreetMap` in the app is the free-to-reuse
  source; small towns are thin there.
- The order can change. This is a tool, not legal advice.

## When something breaks

Run `python -m radar doctor`, then look in [docs/HELP.md](docs/HELP.md).

| It says | Do this |
|---|---|
| Google ne abhi rok diya hai | Nothing is lost. Wait an hour or two, press **Aage badhao** |
| Google Maps ne list ka format badal diya hai | Download the newest version from here |
| "Rampurr" nahi mila | Add the state ("Rampur, UP"), type the pincode, or paste a Google Maps link |
| Node.js purana hai | Install the LTS from nodejs.org, or upload `site.zip` by hand |

Using Claude Code in this folder? [CLAUDE.md](CLAUDE.md) tells it how everything fits together.
Why each part works the way it does, with sources and measurements: [RESEARCH.md](RESEARCH.md).

## License

[MIT](LICENSE). Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
Not connected with Google, Cloudflare or any government department.
