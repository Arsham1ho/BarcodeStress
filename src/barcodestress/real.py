"""Helpers for the real-photo test set used by the sim-to-real benchmark."""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np
import zxingcpp

from .validate import FMT_TO_NAME

PHOTO_EXT = (".jpg", ".jpeg", ".png", ".heic", ".webp")


def autolabel(photos: str | Path, out: str | Path, names: list[str]) -> None:
    """Write YOLO label proposals for photos zxing-cpp can decode.

    2D symbols get a box from the decoder's corners. Linear symbols only give the
    scan line, so their box is too thin: those and every photo with no decode are
    listed in review.csv for a person to draw or correct (CVAT, Label Studio or
    any YOLO tool). Nothing here is ground truth until it has been reviewed.
    """
    photos, out = Path(photos), Path(out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "labels").mkdir(parents=True, exist_ok=True)
    rows = []
    files = sorted(p for p in photos.iterdir() if p.suffix.lower() in PHOTO_EXT)
    for p in files:
        img = cv2.imread(str(p))
        if img is None:
            rows.append([p.name, "", "", "unreadable file"])
            continue
        # phone photos are large; 1600 px on the long side keeps the decode fast
        s = 1600 / max(img.shape[:2])
        if s < 1:
            img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out / "images" / (p.stem + ".jpg")), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        H, W = img.shape[:2]
        found = zxingcpp.read_barcodes(img, try_denoise=True)
        lines = []
        note = "no decode: draw the box by hand"
        for r in found:
            name = FMT_TO_NAME.get(r.format)
            if name not in names:
                continue
            pos = r.position
            pts = np.array([[q.x, q.y] for q in (pos.top_left, pos.top_right, pos.bottom_right, pos.bottom_left)], float)
            x0, y0 = pts.min(0)
            x1, y1 = pts.max(0)
            lines.append(f"{names.index(name)} {(x0 + x1) / 2 / W:.6f} {(y0 + y1) / 2 / H:.6f} {(x1 - x0) / W:.6f} {(y1 - y0) / H:.6f}")
            note = "linear: box is the scan line, extend it to the bars" if name in ("ean13", "code128") else "check"
            rows.append([p.name, name, r.text, note])
        if lines:
            (out / "labels" / (p.stem + ".txt")).write_text("\n".join(lines) + "\n")
        else:
            rows.append([p.name, "", "", note])
    with open(out / "review.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["photo", "symbology", "decoded", "action"])
        w.writerows(rows)
    if not (out / "conditions.csv").exists():
        with open(out / "conditions.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["photo", "condition", "severity", "notes"])
            for p in files:
                w.writerow([p.stem + ".jpg", "", "", ""])
    decoded = sum(1 for r in rows if r[2])
    print(f"{len(files)} photos, {decoded} decodes proposed; review {out / 'review.csv'}, fill {out / 'conditions.csv'}")
