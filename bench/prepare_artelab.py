"""Build the real-photo test set: 150 camera-phone photos of EAN-13 barcodes.

    uv run python bench/prepare_artelab.py --out bench/real/artelab-150

Source: ArTe-Lab 1D barcode collection (University of Insubria), 365 photos of
product barcodes taken with common camera phones, 640x480, each with a
pixel-exact detection mask. Licence: Creative Commons Attribution 3.0
(stated in the dataset's Readme.txt). Ground-truth digits come from the Medium
1D collection's .txt files where the file names match.

Each photo is tagged with a capture condition measured from the pixels, in this
order of precedence:
  glare      >= 1% of the barcode's box clipped to white (>= 250)
  low_light  barcode box mean < 70 or whole frame mean < 65 (of 255)
  blur       variance of the Laplacian in the box < 300 (defocus or motion)
  angle      mask fills < 93% of its minimum-area rectangle (skewed or curved)
  clean      none of the above
All glare, low light, blur and angle photos are kept (105) and the rest of the
150 are clean photos spread evenly through the collection.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np

EXT = "https://artelab.dista.uninsubria.it/downloads/datasets/barcode/hough_barcode_1d/1d_barcode_extended_plain.zip"
MED = "https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.zip"
UA = {"User-Agent": "barcodestress-benchmark"}


def fetch(url: str, cache: Path) -> zipfile.ZipFile:
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
            cache.write_bytes(r.read())
    return zipfile.ZipFile(cache)


def tag(m: dict) -> str:
    if m["clip"] >= 0.01:
        return "glare"
    if m["crop_mean"] < 70 or m["mean"] < 65:
        return "low_light"
    if m["sharp"] < 300:
        return "blur"
    if m["fill"] < 0.93:
        return "angle"
    return "clean"


def measure(img: np.ndarray, mask: np.ndarray) -> tuple[dict, list[tuple[int, int, int, int]]]:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    on = (mask > 128).astype(np.uint8)
    cnts, _ = cv2.findContours(on, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnts = [c for c in cnts if cv2.contourArea(c) >= 200]
    boxes = [cv2.boundingRect(c) for c in cnts]
    ys, xs = np.nonzero(on)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    crop = g[y0 : y1 + 1, x0 : x1 + 1]
    c = max(cnts, key=cv2.contourArea)
    (_, _), (rw, rh), _ = cv2.minAreaRect(c)
    m = {"mean": float(g.mean()), "crop_mean": float(crop.mean()), "clip": float((crop >= 250).mean()),
         "sharp": float(cv2.Laplacian(crop, cv2.CV_64F).var()), "fill": float(cv2.contourArea(c) / max(1.0, rw * rh))}
    return m, boxes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("bench/real/artelab-150"))
    ap.add_argument("--cache", type=Path, default=Path("real/raw"))
    ap.add_argument("--n", type=int, default=150)
    a = ap.parse_args()

    ext = fetch(EXT, a.cache / "1d_barcode_extended_plain.zip")
    med = fetch(MED, a.cache / "medium_barcode_1d.zip")
    readme = med.read("BarcodeDatasets/Readme.txt").decode(errors="ignore")
    assert "Creative Commons Attribution 3.0" in readme, "licence text changed upstream; check before redistributing"
    digits = {}
    for n in med.namelist():
        if n.endswith(".jpg.txt") or n.endswith(".JPG.txt"):
            digits[Path(n).name.split(".")[0]] = med.read(n).decode(errors="ignore").strip()

    items = []
    for n in sorted(ext.namelist()):
        if "/Original/" not in n or not n.endswith(".png"):
            continue
        stem = Path(n).stem
        img = cv2.imdecode(np.frombuffer(ext.read(n), np.uint8), cv2.IMREAD_COLOR)
        mask = cv2.imdecode(np.frombuffer(ext.read(n.replace("/Original/", "/Detection/")), np.uint8), cv2.IMREAD_GRAYSCALE)
        m, boxes = measure(img, mask)
        items.append({"stem": stem, "tag": tag(m), "metrics": m, "boxes": boxes, "digits": digits.get(stem, ""), "img": img})

    hard = [i for i in items if i["tag"] != "clean"]
    clean = [i for i in items if i["tag"] == "clean"]
    k = max(0, a.n - len(hard))
    step = len(clean) / max(1, k)
    chosen = sorted(hard + [clean[int(j * step)] for j in range(k)], key=lambda i: i["stem"])[: a.n]

    (a.out / "images").mkdir(parents=True, exist_ok=True)
    (a.out / "labels").mkdir(parents=True, exist_ok=True)
    rows = []
    for i in chosen:
        name = f"{i['stem']}.jpg"
        cv2.imwrite(str(a.out / "images" / name), i["img"], [cv2.IMWRITE_JPEG_QUALITY, 95])
        H, W = i["img"].shape[:2]
        lines = [f"0 {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}" for x, y, w, h in i["boxes"]]
        (a.out / "labels" / f"{i['stem']}.txt").write_text("\n".join(lines) + "\n")
        mm = i["metrics"]
        rows.append([name, i["tag"], "", i["digits"], f"{mm['mean']:.0f}", f"{mm['clip']:.3f}", f"{mm['sharp']:.0f}", f"{mm['fill']:.3f}"])
    with open(a.out / "conditions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["photo", "condition", "severity", "digits", "frame_mean", "clipped", "sharpness", "mask_fill"])
        w.writerows(rows)
    counts = {t: sum(r[1] == t for r in rows) for t in ("clean", "glare", "low_light", "blur", "angle")}
    (a.out / "SOURCES.md").write_text(f"""# Real-photo test set: ArTe-Lab, 150 photos

{len(rows)} camera-phone photos of product EAN-13 barcodes from the ArTe-Lab 1D barcode
collection, University of Insubria, selected by `bench/prepare_artelab.py`.
Conditions measured from the pixels: {json.dumps(counts)}.
Boxes come from the dataset's pixel-exact detection masks. `digits` is the
ground truth where the Medium 1D collection has it.

Licence: Creative Commons Attribution 3.0 (http://creativecommons.org/licenses/by/3.0/).
Images converted from PNG to JPEG (quality 95); otherwise unchanged.

Please cite:
- A. Zamberletti, I. Gallo, S. Albertini. Robust Angle Invariant 1D Barcode Detection. ACPR 2013.
- A. Zamberletti, I. Gallo, M. Carullo, E. Binaghi. Neural Image Restoration For Decoding 1-D Barcodes
  Using Common Camera Phones. Computer Vision, Imaging and Computer Graphics, Springer, 2011.

Source pages:
- https://artelab.dista.uninsubria.it/downloads/datasets/barcode/hough_barcode_1d/hough_barcode_1d.html
- https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.html
""")
    print(f"{len(rows)} photos -> {a.out}: {counts}")


if __name__ == "__main__":
    main()
