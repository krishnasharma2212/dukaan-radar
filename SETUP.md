# Setup

The app needs Python 3.9 or newer and nothing else. Five minutes, once.

## Windows

1. On the [GitHub page](https://github.com/krishnasharma2212/dukaan-radar): green **Code** button, **Download ZIP**.
2. Right-click the ZIP, **Extract All**. Don't run it from inside the ZIP.
3. Double-click **START.cmd**.
   - Windows may say "Windows protected your PC" because the file came from the internet: **More info**, **Run anyway**.
     It's a 30-line text file; open it in Notepad first if you like.
   - No Python? It offers to install the official one with winget. Say Y, wait, close the window, start again.
4. Your browser opens the app. Keep the black window open while you use it. **Ctrl + C** stops it.

Try it with made-up shops first: open a terminal in the folder and run `.\START.cmd --demo`.

## Mac

Install Python from [python.org](https://www.python.org/downloads/), then in Terminal:

```
git clone https://github.com/krishnasharma2212/dukaan-radar
cd dukaan-radar
./start.sh
```

## Linux

Python is already there. Same three lines as on a Mac.

## To put websites online

- A free [Cloudflare account](https://dash.cloudflare.com/sign-up). No card needed.
- For one-click publishing: [Node.js](https://nodejs.org) 22.12 or newer (the LTS). The first publish downloads Cloudflare's
  own tool, `wrangler`, and opens a login page in your browser. Without Node.js, upload `site.zip` by hand:
  [docs/2-WEBSITE.md](docs/2-WEBSITE.md).

## Check it

```
python -m radar doctor
```

Every line should say OK. Node.js may say NAHI if you upload by hand.

## Updating

Your lists and clients live in the `data` folder.

- With git: `git pull`.
- With the ZIP: extract the new version, then copy your old `data` folder into it.

Keep a copy of `data` somewhere safe (a pen drive, your own Drive). It's the only thing you can't download again.

## Removing it

Delete the folder. Nothing is installed anywhere else. Websites that are already online stay online.
