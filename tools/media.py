"""Makes the pictures in docs/media from the demo town. For maintainers. No real shop may appear in this repo.

pip install playwright          (it uses the Chrome you already have; ffmpeg must be installed too)
python tools/media.py
"""

import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from radar import demo, server  # noqa: E402

MEDIA = ROOT / "docs" / "media"
WIDTH, FPS = 800, 10


def film(page, folder):
    """The scan as frames, each with the moment it was taken."""
    page.select_option("#radius", "5")
    page.wait_for_timeout(2500)                                  # let the map pictures load
    page.click("#go")
    started, frames = time.time(), []
    while page.inner_text("#go") == "Roko" or time.time() - started < 3:
        file = folder / f"{len(frames):04d}.png"
        page.screenshot(path=str(file))
        frames.append((time.time() - started, file))
    page.wait_for_timeout(600)
    page.screenshot(path=str(folder / "last.png"))
    frames.append((frames[-1][0] + 0.2, folder / "last.png"))
    return frames


def to_gif(frames, folder, target):
    script = ""
    for (at, file), (then, _) in zip(frames, frames[1:] + [(frames[-1][0] + 2.5, None)]):
        script += f"file '{file.as_posix()}'\nduration {then - at:.3f}\n"
    (folder / "frames.txt").write_text(script + f"file '{frames[-1][1].as_posix()}'\n", encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(folder / "frames.txt"), "-vf",
                    f"fps={FPS},scale={WIDTH}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];"
                    "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", str(target)], check=True)


def main():
    MEDIA.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp, sync_playwright() as p:
        folder = Path(temp)
        radar = server.Radar(folder / "data", search=demo.make_search(), is_demo=True)
        radar.store.place("Namuna Nagar", demo.CENTRE)
        retail, _ = demo.fill(radar.clients)
        radar.clients.published(retail["slug"], "namuna-medical.example.com")
        web = server.make(radar, 0)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{web.server_address[1]}"
        browser = p.chromium.launch(channel="chrome", headless=True)

        page = browser.new_page(viewport={"width": 1280, "height": 760})
        page.goto(address)
        to_gif(film(page, folder), folder, MEDIA / "radar.gif")
        page.set_viewport_size({"width": 1440, "height": 860})
        page.locator("#pane .row").nth(2).click()
        page.wait_for_timeout(2500)
        page.screenshot(path=str(MEDIA / "today.jpg"), type="jpeg", quality=82)

        phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1.6, is_mobile=True)
        phone.goto(f"{address}/client/{retail['slug']}/site/")
        phone.screenshot(path=str(MEDIA / "website.jpg"), type="jpeg", quality=86)
        sheet = browser.new_page(viewport={"width": 900, "height": 1250})
        sheet.goto(f"{address}/client/{retail['slug']}/poster.html")
        sheet.locator(".sheet").screenshot(path=str(MEDIA / "poster.jpg"), type="jpeg", quality=86)
        browser.close()
        web.shutdown()
        radar.store.close()
    for file in sorted(MEDIA.iterdir()):
        print(f"{file.name}: {file.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
