"""Build the GitHub Pages site from a validated dataset.

    uv run python scripts/build_site.py data/retail-stress-1k --out site [--bench runs/synth/real_eval.md]

Every number on the landing page is computed here from validation.json and the
COCO attributes, not typed by hand.
"""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from barcodestress.report import page, wilson

REPO = "https://github.com/Arsham1ho/BarcodeStress"
NAV = (f'<nav><a href="index.html">BarcodeStress</a><a href="report/index.html">Validation report</a>'
       f'<a href="card.html">Dataset card</a><a href="sample.zip">Sample (48 images)</a><a href="{REPO}">GitHub</a></nav>')


def rate(rows, pred):
    sel = [r for r in rows if pred(r)]
    k = sum(r["read"] for r in sel)
    return k, len(sel)


def pct(k, n):
    return f"{k / n:.0%}" if n else "n/a"


def samples(ds: Path, coco: dict, out: Path) -> None:
    want = [("clean", 0), ("low_light", 2), ("glare", 1), ("motion_blur", 2),
            ("perspective", 3), ("low_light", 3), ("glare", 2), ("perspective", 2)]
    tiles = []
    used = set()
    for cond, sev in want:
        im = next(i for i in coco["images"] if i["attributes"]["condition"] == cond and i["attributes"]["severity"] == sev
                  and i["id"] not in used and i["id"] > 40)
        used.add(im["id"])
        t = cv2.resize(cv2.imread(str(ds / im["file_name"])), (480, 360), interpolation=cv2.INTER_AREA)
        tiles.append(t)
    grid = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
    cv2.imwrite(str(out), grid, [cv2.IMWRITE_JPEG_QUALITY, 84])


def sample_zip(ds: Path, coco: dict, out: Path, n: int = 48) -> None:
    keep = coco["images"][:n]
    ids = {i["id"] for i in keep}
    sub = {**coco, "images": keep, "annotations": [a for a in coco["annotations"] if a["image_id"] in ids]}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for im in keep:
            z.write(ds / im["file_name"], f"sample/{im['file_name']}")
            stem = Path(im["file_name"]).stem
            z.write(ds / "labels" / f"{stem}.txt", f"sample/labels/{stem}.txt")
        z.writestr("sample/annotations/coco.json", json.dumps(sub, indent=1))
        for f in ("DATASET_CARD.md", "template.yaml", "data.yaml"):
            z.write(ds / f, f"sample/{f}")
        z.writestr("sample/README.txt",
                   f"The first {n} images of the dataset described in DATASET_CARD.md, with COCO and YOLO labels.\n"
                   "Rebuild the whole dataset with: barcodestress generate template.yaml --out retail-stress\n"
                   "Backgrounds: CC0 photos from Poly Haven (polyhaven.com) and generated surfaces.\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--out", type=Path, default=Path("site"))
    ap.add_argument("--bench", type=Path, help="real_eval.md from bench/eval_real.py")
    a = ap.parse_args()
    ds, out = a.dataset, a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    v = json.loads((ds / "validation.json").read_text())
    coco = json.loads((ds / "annotations" / "coco.json").read_text())
    attrs = {i["file_name"]: i["attributes"] for i in coco["images"]}
    rows = v["rows"]
    n = len(rows)

    shutil.copytree(ds / "report", out / "report")
    (out / "report" / "index.html").write_text(
        page((ds / "report" / "report.md").read_text(), "BarcodeStress validation report",
             NAV.replace('href="', 'href="../').replace('href="../https', 'href="https')))
    (out / "card.html").write_text(page((ds / "DATASET_CARD.md").read_text(), "BarcodeStress dataset card", NAV))
    samples(ds, coco, out / "samples.jpg")
    shutil.copy(ds / "report" / "read_rate.png", out / "read_rate.png")
    sample_zip(ds, coco, out / "sample.zip")

    hit = sum(i["attributes"]["print_grade"] == i["attributes"]["print_grade_target"] for i in coco["images"])
    read = sum(r["read"] for r in rows)
    status = defaultdict(int)
    for r in rows:
        status[r["status"]] += 1
    problems = defaultdict(int)
    for r in rows:
        for p in r["problems"]:
            problems[p] += 1

    conds = ["motion_blur", "perspective", "glare", "low_light"]
    k0, n0 = rate(rows, lambda r: r["condition"] == "clean")
    cond_rows = "\n".join(
        f"| {c.replace('_', ' ')} | " + " | ".join(
            pct(*rate(rows, lambda r, c=c, s=s: r["condition"] == c and r["severity"] == s)) for s in (1, 2, 3)) + " |"
        for c in conds)
    grade_cells = " | ".join(pct(*rate(rows, lambda r, g=g: r["print_grade"] == g and r["severity"] <= 1)) for g in "ABCDF")
    per_cell = n // 13
    lo, hi = wilson(per_cell // 2, per_cell)
    misreads = [r for r in rows if "misread" in r["problems"] or "other_code" in r["problems"]]
    mis_lines = "\n".join(
        f"- `{r['payload']}` ({r['symbology']}, {r['condition'].replace('_', ' ')} {r['severity']}) read as "
        + ", ".join(f"`{d['text']}` ({d['format']})" for d in r["decoded"])
        for r in misreads) or "- none in this run"
    bench = ""
    if a.bench and a.bench.exists():
        body = a.bench.read_text().split("\n", 1)[1]
        bench = "## Sim-to-real: synthetic training, real phone photos\n\n" + body
    else:
        bench = ("## Sim-to-real\n\nA YOLOv8n detector trained only on BarcodeStress images is tested on real phone "
                 "photos of product barcodes. The real-photo results will appear here once the test set is "
                 "captured and labelled; the scripts and capture protocol are in "
                 f"[bench/]({REPO}/tree/main/bench).")

    md = f"""# BarcodeStress

Synthetic barcode and QR datasets for the conditions where scanning fails: low
light, glare, motion blur, steep angles and damaged labels. Every label's print
quality is measured to ISO/IEC 15416 grades A to F, every image is annotated
(COCO and YOLO) and decoded, and every dataset can be rebuilt byte for byte from
its seed.

![Sample frames: clean, low light, glare, motion blur, steep tilt](samples.jpg)

## This dataset

{n:,} images from `templates/retail-stress.yaml`, seed 7: EAN-13, Code 128, GS1 QR
and GS1 Data Matrix labels on CC0 surface photos and generated surfaces.

- Measured print grade equal to the target grade for **{hit} of {n}** labels.
- Validation: **{status.get('generator_bug', 0)}** generator bugs, **{problems.get('box_drift', 0)}** boxes off the decoded symbol, **{len(v['exact_duplicates']) + len(v['near_duplicates'])}** duplicates, **{len(v['yolo_coco_mismatches'])}** COCO and YOLO disagreements.
- zxing-cpp read **{read} of {n}** frames.

![Read rate by condition and by print grade](read_rate.png)

| condition | severity 1 | 2 | 3 |
|---|---|---|---|
| clean (severity 0) | {pct(k0, n0)} | | |
{cond_rows}

Read rate by measured print grade, clean and severity 1 captures only:

| A | B | C | D | F |
|---|---|---|---|---|
| {grade_cells} |

Each cell is about {per_cell} images, so a rate near 50% is good to about
{lo:.0%} to {hi:.0%}. Intervals for every cell are in the [validation report](report/index.html).

### Misreads found

A decoder returning a wrong code is worse than returning nothing:

{mis_lines}

{bench}

## Use it

```
git clone {REPO}
cd BarcodeStress && uv sync
uv run barcodestress generate templates/retail-stress.yaml --out data/retail --count 1000
uv run barcodestress validate data/retail
uv run barcodestress verify data/retail
```

Method, limits and the template format are in the [README]({REPO}#readme).
"""
    (out / "index.html").write_text(page(md, "BarcodeStress: synthetic barcode datasets under hard conditions", NAV))
    (out / ".nojekyll").write_text("")
    print(f"site: {out / 'index.html'}")


if __name__ == "__main__":
    main()
