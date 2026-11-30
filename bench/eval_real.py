"""Test a detector on real phone photos, per capture condition.

    uv run --extra bench python bench/eval_real.py runs/synth/train/weights/best.pt real/test

`real/test` is a reviewed YOLO folder (images/, labels/) with conditions.csv
(photo, condition, severity, notes), as written by `barcodestress autolabel`.

Reports:
  mAP50 and mAP50-95 for the whole set (ultralytics val)
  per condition: detection recall at IoU 0.5, and decode rate three ways:
    full frame     zxing-cpp on the whole photo
    detector crop  zxing-cpp on each detected box with a 20% margin
    either         the code was read by one of the two
Results go to <out>/real_eval.json and real_eval.md.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml
import zxingcpp


def iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def load_boxes(label: Path, W: int, H: int) -> list[tuple[int, list[float]]]:
    out = []
    if label.exists():
        for line in label.read_text().split("\n"):
            if line.strip():
                c, cx, cy, w, h = map(float, line.split())
                out.append((int(c), [(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("weights", type=Path)
    ap.add_argument("real", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--names", default="ean13,code128,qr,datamatrix")
    ap.add_argument("--note", default="", help="what model this is, shown on the site")
    a = ap.parse_args()
    out = a.out or a.weights.parent.parent
    names = a.names.split(",")

    from ultralytics import YOLO

    model = YOLO(str(a.weights))
    data = {"train": str((a.real / "images").resolve()), "val": str((a.real / "images").resolve()),
            "names": dict(enumerate(names))}
    (out / "real.yaml").write_text(yaml.safe_dump(data))
    metrics = model.val(data=str(out / "real.yaml"), split="val", plots=False, verbose=False)
    summary = {"mAP50": float(metrics.box.map50), "mAP50_95": float(metrics.box.map)}

    conds, digits = {}, {}
    cpath = a.real / "conditions.csv"
    if cpath.exists():
        for row in csv.DictReader(cpath.open()):
            conds[row["photo"]] = (row["condition"] or "unlabelled") + (f" {row['severity']}" if row.get("severity") else "")
            if row.get("digits"):
                digits[row["photo"]] = row["digits"].lstrip("0")

    per = defaultdict(lambda: defaultdict(int))
    for img_path in sorted((a.real / "images").glob("*.jpg")):
        img = cv2.imread(str(img_path))
        H, W = img.shape[:2]
        gt = load_boxes(a.real / "labels" / (img_path.stem + ".txt"), W, H)
        c = conds.get(img_path.name, "unlabelled")
        pred = model.predict(img, conf=a.conf, verbose=False)[0]
        boxes = pred.boxes.xyxy.cpu().numpy() if len(pred.boxes) else np.zeros((0, 4))
        full = {r.text for r in zxingcpp.read_barcodes(img)}
        crop_reads = set()
        for x0, y0, x1, y1 in boxes:
            mx, my = 0.2 * (x1 - x0), 0.2 * (y1 - y0)
            crop = img[max(0, int(y0 - my)) : int(y1 + my), max(0, int(x0 - mx)) : int(x1 + mx)]
            if crop.size:
                crop_reads |= {r.text for r in zxingcpp.read_barcodes(crop)}
        for _, g in gt:
            per[c]["symbols"] += 1
            per[c]["detected"] += int(any(iou(g, b) >= 0.5 for b in boxes))
        # decode counts are per photo: was any code in the photo read
        per[c]["photos"] += 1
        per[c]["read_full"] += int(bool(full))
        per[c]["read_crop"] += int(bool(crop_reads))
        per[c]["read_either"] += int(bool(full | crop_reads))
        # where the true digits are known, a read is right or a misread
        truth = digits.get(img_path.name)
        if truth:
            reads = {t.lstrip("0") for t in full | crop_reads}
            per[c]["with_truth"] += 1
            per[c]["correct"] += int(truth in reads)
            per[c]["misread"] += int(bool(reads - {truth}))

    rows = []
    for c in sorted(per):
        p = per[c]
        rows.append({
            "condition": c, "photos": p["photos"], "symbols": p["symbols"],
            "recall50": p["detected"] / max(1, p["symbols"]),
            "read_full": p["read_full"] / max(1, p["photos"]),
            "read_crop": p["read_crop"] / max(1, p["photos"]),
            "read_either": p["read_either"] / max(1, p["photos"]),
            "with_truth": p["with_truth"], "correct": p["correct"], "misread": p["misread"],
        })
    summary["per_condition"] = rows
    if a.note:
        summary["note"] = a.note
    summary["with_truth"] = sum(r["with_truth"] for r in rows)
    summary["correct"] = sum(r["correct"] for r in rows)
    summary["misread"] = sum(r["misread"] for r in rows)
    (out / "real_eval.json").write_text(json.dumps(summary, indent=1))
    md = [f"# Real-photo test: {a.weights}", "",
          f"mAP50 {summary['mAP50']:.3f}, mAP50-95 {summary['mAP50_95']:.3f} on {sum(r['photos'] for r in rows)} photos.", "",
          "| condition | photos | recall@0.5 | read: full frame | read: detector crop | read: either |", "|---|---|---|---|---|---|"]
    md += [f"| {r['condition']} | {r['photos']} | {r['recall50']:.0%} | {r['read_full']:.0%} | {r['read_crop']:.0%} | {r['read_either']:.0%} |" for r in rows]
    md += ["", f"Photos with known digits: {summary['with_truth']}; read correctly {summary['correct']}, misread {summary['misread']}."]
    (out / "real_eval.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
