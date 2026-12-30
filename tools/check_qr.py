"""Reads our own QR codes back with a real scanner (OpenCV). For maintainers, after touching radar/qr.py.

pip install opencv-python-headless
python tools/check_qr.py
"""

import sys
from pathlib import Path

import cv2
import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from radar import qr  # noqa: E402

readers = [cv2.QRCodeDetectorAruco(), cv2.QRCodeDetector()]
missed = 0
for length in range(12, 152, 3):
    text = ("https://" + "dukaan-ka-naam-" * 12)[:length - 4] + ".dev"
    grid = numpy.array(qr.matrix(text), dtype="uint8")
    picture = numpy.kron(numpy.pad(1 - grid, 4, constant_values=1) * 255, numpy.ones((8, 8), dtype="uint8")).astype("uint8")
    if text not in [reader.detectAndDecode(picture)[0] for reader in readers]:
        missed += 1
        print(f"NOT READ: {length} letters, {len(grid)} squares wide")
print("all read" if not missed else f"{missed} not read")
sys.exit(bool(missed))
