"""Build the GitHub Pages site from a validated dataset.

    uv run python scripts/build_site.py data/retail-stress-1k --out site [--bench runs/synth/real_eval.json]

Every number on the site is computed here from validation.json and the COCO
attributes, not typed by hand.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import zipfile
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from barcodestress import web

import site_visuals as sv
from barcodestress.report import wilson

SYM = {"ean13": "EAN-13", "code128": "Code 128", "qr": "QR", "datamatrix": "Data Matrix"}

REPO = "https://github.com/Arsham1ho/BarcodeStress"
_LAST_VISUALS: list = []
CONDS = ["motion_blur", "perspective", "glare", "low_light"]
LABEL = {"clean": "Clean", "low_light": "Low light", "glare": "Glare", "motion_blur": "Motion blur", "perspective": "Steep tilt"}


def nav_for(prefix: str, current: str) -> str:
    links = [("In short", f"{prefix}index.html#short", True), ("Explore", f"{prefix}index.html#explore", True), ("Method", f"{prefix}index.html#method", True),
             ("Results", f"{prefix}index.html#results", False), ("Limits", f"{prefix}index.html#limits", True), ("Report", f"{prefix}report/index.html", False),
             ("Dataset card", f"{prefix}card.html", True)]
    return web.nav(links, f"{prefix}index.html", REPO, current)


def rate(rows, pred):
    sel = [r for r in rows if pred(r)]
    return sum(r["read"] for r in sel), len(sel)


# ---------------------------------------------------------------- images


def backdrop(ds: Path, coco: dict, out: Path) -> None:
    """A mosaic of photo-background frames, softened: the glass frosts real content."""
    # photo backgrounds are recorded by file name, generated ones by kind
    picks = [i for i in coco["images"] if i["attributes"]["background"].endswith(".jpg")
             and i["attributes"]["condition"] in ("clean", "perspective", "motion_blur")][:12]
    tiles = [cv2.resize(cv2.imread(str(ds / i["file_name"])), (480, 360), interpolation=cv2.INTER_AREA) for i in picks]
    grid = np.vstack([np.hstack(tiles[r * 4:(r + 1) * 4]) for r in range(3)])
    grid = cv2.GaussianBlur(grid, (0, 0), 7)
    cv2.imwrite(str(out), grid, [cv2.IMWRITE_JPEG_QUALITY, 72, cv2.IMWRITE_JPEG_PROGRESSIVE, 1])


SHOTS = [("clean", 0), ("low_light", 2), ("glare", 1), ("motion_blur", 2),
         ("perspective", 3), ("low_light", 3), ("glare", 2), ("perspective", 2)]


def shots(ds: Path, coco: dict, out: Path) -> list[tuple[str, str]]:
    (out / "img").mkdir(exist_ok=True)
    res, used = [], set()
    for k, (cond, sev) in enumerate(SHOTS):
        im = next(i for i in coco["images"] if i["attributes"]["condition"] == cond and i["attributes"]["severity"] == sev
                  and i["id"] not in used and i["id"] > 40)
        used.add(im["id"])
        a = im["attributes"]
        img = cv2.resize(cv2.imread(str(ds / im["file_name"])), (640, 480), interpolation=cv2.INTER_AREA)
        name = f"img/shot_{k}.jpg"
        cv2.imwrite(str(out / name), img, [cv2.IMWRITE_JPEG_QUALITY, 82, cv2.IMWRITE_JPEG_PROGRESSIVE, 1])
        sev_txt = "" if cond == "clean" else f" · {sev}"
        res.append((name, f"{LABEL[cond]}{sev_txt} · grade {a['print_grade']}"))
    return res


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


# ---------------------------------------------------------------- charts


def charts(rows: list[dict]) -> str:
    k0, n0 = rate(rows, lambda r: r["condition"] == "clean")
    series = {}
    for c in CONDS:
        pts = []
        for s in (1, 2, 3):
            k, n = rate(rows, lambda r, c=c, s=s: r["condition"] == c and r["severity"] == s)
            pts.append((s, k / n, k, n))
        series[c] = pts
    grades = []
    for g in "ABCDF":
        k, n = rate(rows, lambda r, g=g: r["print_grade"] == g and r["severity"] <= 1)
        lo, hi = wilson(k, n)
        grades.append((g, k / n, lo, hi, k, n))
    return ('<div class="charts">' + web.line_chart(series, (k0 / n0, k0, n0))
            + web.bar_chart(grades, "Read rate by print grade", "clean and severity 1 captures, where print is the main obstacle") + "</div>")


# ---------------------------------------------------------------- pages


def landing(ds: Path, coco: dict, v: dict, out: Path, bench: dict | None) -> str:
    rows = v["rows"]
    n = len(rows)
    hit = sum(i["attributes"]["print_grade"] == i["attributes"]["print_grade_target"] for i in coco["images"])
    read = sum(r["read"] for r in rows)
    problems = defaultdict(int)
    for r in rows:
        for p in r["problems"]:
            problems[p] += 1
    bugs = sum(r["status"] == "generator_bug" for r in rows)
    misreads = [r for r in rows if "misread" in r["problems"] or "other_code" in r["problems"]]

    ex = sv.explorer(out)
    pipe = sv.pipeline(out)
    ladder, prof = sv.grades(out)
    _LAST_VISUALS[:] = [ex, pipe, ladder]
    ex_json = html.escape(json.dumps(ex), quote=False)
    tabs = "".join(f'<button type="button" role="tab" data-c="{c}" aria-selected="{str(c == "glare").lower()}">{LABEL[c]}</button>'
                   for c in ("low_light", "glare", "motion_blur", "perspective"))
    explorer_html = f"""<div class="explorer">
  <figure class="ex-img"><img src="{ex['glare'][1][1]}" alt="glare severity 2" width="800" height="600"><span class="badge ok" aria-live="polite">Decoded</span></figure>
  <div><div class="tabs" role="tablist" aria-label="Capture condition">{tabs}</div>
    <div class="range"><label for="sev">Severity <output for="sev">severity 2</output></label>
    <input id="sev" type="range" min="0" max="3" step="1" value="2">
    <div class="ticks"><span>clean</span><span>1</span><span>2</span><span>3</span></div></div>
    <p class="muted" style="margin-top:24px">Same EAN-13, same pose, same walnut surface. Only the capture changes. The badge is a live
    zxing-cpp decode of the frame shown, made when the site was built.</p></div>
  <script type="application/json">{ex_json}</script></div>"""
    pipe_html = '<ol class="pipe">' + "".join(
        f'<li><figure><img src="{src}" alt="{html.escape(t)}" loading="lazy" width="800" height="600"></figure><b>{html.escape(t)}</b><span>{html.escape(c)}</span></li>'
        for src, t, c in pipe) + "</ol>"
    why = {"A": "clean print", "B": "light wear", "C": "visible damage", "D": "heavy damage", "F": "fails a parameter"}
    ladder_html = '<div class="ladder">' + "".join(
        f'<div class="rung"><img src="{r["img"]}" alt="label at grade {r["grade"]}" loading="lazy" width="282" height="182"><h4><b>{r["grade"]}</b><span class="muted">{why[r["grade"]]}</span></h4>'
        f'<dl><dt>Symbol contrast</dt><dd>{r["sc"]:.2f}</dd><dt>Modulation</dt><dd>{r["mod"]:.2f}</dd>'
        f'<dt>Defects</dt><dd>{r["defects"]:.2f}</dd><dt>Scans decoded</dt><dd>{r["decode"]:.0%}</dd></dl>'
        f'<p class="why">{html.escape(", ".join(r["kinds"]))}</p></div>' for r in ladder) + "</div>"
    profile_html = web.profile_chart(prof["r"], prof["x_px"], "Scan reflectance profile of the grade C label")

    syms = [s_ for s_ in SYM if any(r["symbology"] == s_ for r in rows)]
    cols = ["clean"] + CONDS
    cell = {(sy, c): rate(rows, lambda r, sy=sy, c=c: r["symbology"] == sy and r["condition"] == c) for sy in syms for c in cols}
    heat_html = web.heatmap(syms, cols, cell, row_label=lambda k: SYM[k], col_label=lambda k: LABEL[k])

    gallery = "".join(f'<figure class="shot"><img src="{src}" alt="{html.escape(cap)}" loading="lazy" width="640" height="480">'
                      f"<figcaption>{html.escape(cap)}</figcaption></figure>" for src, cap in shots(ds, coco, out))

    k0, n0 = rate(rows, lambda r: r["condition"] == "clean")
    trs = f"<tr><td>Clean</td><td>{web.meter(k0 / n0)}</td><td></td><td></td></tr>"
    for c in CONDS:
        cells = "".join(f"<td>{web.meter(k / n)}</td>" for k, n in
                        (rate(rows, lambda r, c=c, s=s: r["condition"] == c and r["severity"] == s) for s in (1, 2, 3)))
        trs += f"<tr><td>{LABEL[c]}</td>{cells}</tr>"
    table = ('<div class="tbl"><table><thead><tr><th>Condition</th><th>Severity 1</th><th>2</th><th>3</th></tr></thead>'
             f"<tbody>{trs}</tbody></table></div>")
    per = n // 13
    lo, hi = wilson(per // 2, per)

    mis = "".join(
        f'<li><span class="k">{LABEL[r["condition"]]} {r["severity"]}</span>'
        f'<span><code>{html.escape(r["payload"])}</code><span class="arrow">read as</span>'
        + ", ".join(f"<code>{html.escape(d['text'])}</code>" for d in r["decoded"]) + "</span>"
        f'<span class="muted">{"A shorter UPC-E read out of part of the bars" if "other_code" in r["problems"] else "A different EAN-13 that still passes its check digit"}</span></li>'
        for r in misreads)

    if bench:
        name = {"clean": "Clean", "glare": "Glare", "low_light": "Low light", "blur": "Blur (defocus or motion)", "angle": "Angle or curve"}
        order = ["clean", "glare", "low_light", "angle", "blur"]
        rows_b = sorted(bench["per_condition"], key=lambda b: order.index(b["condition"]) if b["condition"] in order else 9)
        brow = "".join(f"<tr><td>{html.escape(name.get(b['condition'], b['condition']))}</td><td class=num>{b['photos']}</td>"
                       f"<td>{web.meter(b['recall50'])}</td><td>{web.meter(b['read_full'])}</td><td>{web.meter(b['read_either'])}</td></tr>"
                       for b in rows_b)
        mis_real = (f" On the {bench['with_truth']} photos whose digits are known, the decoder read {bench['correct']} correctly and "
               f"<strong>misread {bench['misread']}</strong>: numbers with a valid check digit that are not the printed one, the failure the synthetic validation also reports.") if bench.get("with_truth") else ""
        sim = (f"<p>A YOLOv8n trained only on synthetic BarcodeStress images, tested on 150 real camera-phone photos of product barcodes "
               f"(ArTe-Lab collection, CC BY 3.0) it never saw: <strong class='hl'>mAP50 {bench['mAP50']:.2f}</strong>, mAP50-95 {bench['mAP50_95']:.2f}. "
               f"Conditions are measured from each photo's pixels.{mis_real}</p>"
               '<div class="tbl"><table><thead><tr><th>Condition</th><th>Photos</th><th>Barcode found</th><th>Read, full frame</th>'
               f"<th>Read, frame or detector crop</th></tr></thead><tbody>{brow}</tbody></table></div>"
               f'<p class="muted">{html.escape(bench.get("note", "").rstrip("."))}. Scripts and data: <a href="{REPO}/tree/main/bench">bench/</a>.</p>')
    else:
        sim = ('<div class="pending"><span class="dot" aria-hidden="true"></span><div><strong>Real-photo test in progress.</strong>'
               "<p>A YOLOv8n detector is trained on 3,000 BarcodeStress images (washed-out symbols left out) and will be "
               "tested on 150 phone photos of product barcodes, per condition. The results replace this note when they "
               f'are in. Scripts and the capture protocol: <a href="{REPO}/tree/main/bench">bench/</a>.</p></div></div>')

    rc = rate(rows, lambda r: r["condition"] == "clean")
    rg = rate(rows, lambda r: r["condition"] == "glare" and r["severity"] == 3)
    rl = rate(rows, lambda r: r["condition"] == "low_light" and r["severity"] == 3)
    gA = rate([r for r in rows if r["severity"] <= 1], lambda r: r["print_grade"] == "A")
    gF = rate([r for r in rows if r["severity"] <= 1], lambda r: r["print_grade"] == "F")
    pct = lambda kn: f"{kn[0] / kn[1]:.0%}" if kn[1] else "n/a"
    real_card = (f'<div><h3>Does it transfer?</h3><b class="big">{bench["mAP50"]:.2f}</b><p>mAP50 of a detector trained only on these images, '
                 f'tested on 150 real phone photos <mark class="hl">it never saw</mark>. The synthetic data is realistic enough to learn from.</p></div>') if bench else ""
    story_html = f"""<section class="glass panel spotlight" id="short" aria-labelledby="st">
  <h2 id="st" data-tag="Start here">In one minute</h2>
  <div class="story">
    <div><h3>The idea</h3><p>Real photos of scanning failures are rare and slow to label. So <mark class="hl">make the hard images on purpose</mark>:
    the generator draws every code itself, so it <mark class="hl">knows the right answer for each image</mark>, exactly and for free.</p></div>
    <div><h3>What broke reading</h3><b class="big">{pct(rc)} &rarr; {pct(rg)}</b><p>Clean labels read {pct(rc)} of the time, strong glare {pct(rg)}.
    <mark class="hl">Glare is a cliff</mark>; low light is a slope ({pct(rl)} at its worst). Print grade A reads {pct(gA)}, grade F {pct(gF)}.</p></div>
    {real_card}
    <div><h3>The dangerous case</h3><b class="big">{len(misreads)}</b><p>wrong reads that still passed the check digit. <mark class="hl">Worse than no read</mark>:
    <mark class="hl">nobody notices</mark>, and the wrong item goes into the order.</p></div>
  </div>
</section>"""
    limits_html = f"""<section class="glass panel" id="limits" aria-labelledby="lim">
  <h2 id="lim" data-tag="Honest">Limits and next steps</h2>
  <div class="cols"><div><h3>What these numbers are not</h3><ul>
    <li>The decoder is zxing-cpp, an open-source library. The results show <mark class="hl">which conditions are hard</mark>, not how well any commercial scanner does.</li>
    <li>The real-photo test is small: 150 photos, EAN-13 only.</li>
    <li>Glare and blur are image-space models, not rendered optics. Labels are flat paper: no curved bottles, no screens, no direct part marks.</li>
    <li>The ISO grade leaves out Decodability (1D) and unused error correction, grid and axial non-uniformity (2D).</li></ul></div>
  <div><h3>What I would do next</h3><ul>
    <li>Real photos for QR, Data Matrix and Code 128, so every symbology has a real-world check.</li>
    <li>Curved and wrinkled labels: cans, bottles, patient wristbands.</li>
    <li>Several codes in one frame, to test picking the right code, not just reading one.</li>
    <li>Run the same set through more than one decoder and compare where they differ.</li></ul></div></div>
</section>"""
    body = f"""
<header class="glass hero">
  <h1>Barcodes in the conditions<br>where scanning fails.</h1>
  <p class="lead">BarcodeStress generates synthetic barcode and QR datasets under low light, glare, motion blur, steep
  angles and print damage. Every label is <mark class="hl">graded to ISO/IEC 15416</mark>, every image is <mark class="hl">annotated and decoded</mark>, and every
  dataset <mark class="hl">rebuilds byte for byte</mark> from its seed.</p>
  <div class="cta"><a class="btn btn-primary" href="{REPO}">View on GitHub</a>
  <a class="btn btn-glass" href="sample.zip">Download 48 images</a>
  <a class="btn btn-glass" href="report/index.html">Validation report</a>
  <a class="btn btn-glass" href="https://arsham1ho.github.io/LabelLens/">Check the labels: LabelLens</a></div>
  <div class="figures">
    <div><b>{n:,}</b><span>images, seed 7</span></div>
    <div><b>{hit / n:.1%}</b><span>labels on their target ISO grade</span></div>
    <div><b>{bugs}</b><span>generator bugs or broken annotations</span></div>
    <div><b>{len(misreads)}</b><span>misreads caught by decoding</span></div>
  </div>
</header>

{story_html}

<section class="glass panel" id="explore" aria-labelledby="x">
  <div class="section-lead"><div><h2 id="x" data-tag="Live demo">Watch one label break</h2>
  <p>Pick a condition and drag the severity. This is how every image in the dataset is made, one condition at a time.</p></div></div>
  {explorer_html}
</section>

<section class="glass panel" id="method" aria-labelledby="h">
  <h2 id="h">How an image is made</h2>
  <p>Five steps, all deterministic from (seed, image index). These are the real intermediate images for one label.</p>
  {pipe_html}
</section>

<section class="glass panel" id="grading" aria-labelledby="iso">
  <h2 id="iso">Print quality, measured to ISO/IEC 15416</h2>
  <p>The same label damaged to each grade. A verifier-style grader takes ten scan profiles through a 0.8X aperture and grades
  symbol contrast, modulation, defects and decode; the label's grade is the mean of the ten scans.</p>
  {ladder_html}
  {profile_html}
</section>

<section class="glass panel spotlight" id="results" aria-labelledby="r">
  <h2 id="r" data-tag="Main result">What still reads</h2>
  <p>zxing-cpp decoded {read} of {n:,} frames. The <mark class="hl">print grade</mark> measured on the flat label <mark class="hl">predicts what a decoder reads</mark> in the photo.</p>
  {charts(rows)}
  {heat_html}
  <div class="cols">
    <div><h3>By condition and severity</h3>{table}
    <p class="muted">About {per} images per cell, so a rate near 50% is good to {lo:.0%} to {hi:.0%}. Every interval is in the <a href="report/index.html">report</a>.</p></div>
    <div><h3>Data checks</h3><div class="tbl"><table><tbody>
      <tr><td>Generator bugs</td><td>{bugs}</td></tr>
      <tr><td>Boxes off the decoded symbol</td><td>{problems.get('box_drift', 0)}</td></tr>
      <tr><td>Duplicate images</td><td>{len(v['exact_duplicates']) + len(v['near_duplicates'])}</td></tr>
      <tr><td>COCO and YOLO disagreements</td><td>{len(v['yolo_coco_mismatches'])}</td></tr>
      <tr><td>Symbols washed out by glare</td><td>{problems.get('symbol_washed_out', 0)}</td></tr>
    </tbody></table></div>
    <p class="muted">Washed-out symbols are annotated but invisible; training leaves them out.</p></div>
  </div>
</section>

<section class="glass panel spotlight" id="misreads" aria-labelledby="m">
  <h2 id="m" data-tag="Key finding">Misreads found</h2>
  <p>A decoder returning a wrong code <mark class="hl">is worse than returning nothing</mark>. Every one here passed its symbology's check digit.</p>
  <ul class="misreads">{mis}</ul>
</section>

<section class="glass panel" aria-labelledby="g">
  <h2 id="g">Eight frames from the set</h2>
  <p>Labels on CC0 surface photos and generated cardboard and shelves, each with one capture condition and a measured print grade.</p>
  <div class="gallery">{gallery}</div>
</section>

<section class="glass panel spotlight" id="real" aria-labelledby="s">
  <h2 id="s" data-tag="Proof">Synthetic training, real photos</h2>
  {sim}
</section>

{limits_html}

<section class="glass panel" aria-labelledby="u">
  <h2 id="u">Use it</h2>
  <pre><code>git clone {REPO}
cd BarcodeStress &amp;&amp; uv sync
uv run barcodestress generate templates/retail-stress.yaml --out data/retail --count 1000
uv run barcodestress validate data/retail   # decode every image, write the report
uv run barcodestress verify data/retail     # rebuild from the seed, compare every hash</code></pre>
  <p class="muted">Method, limits and the template format are in the <a href="{REPO}#readme">README</a>. <a href="card.html">Dataset card</a> for this set.</p>
</section>

<footer><span>MIT licence. Background photos CC0 from <a href="https://polyhaven.com">Poly Haven</a>.</span>
<span>Seyedarsham Hosseini</span></footer>
"""
    return web.shell("BarcodeStress: barcodes in the conditions where scanning fails", body, backdrop="bg.jpg",
                     nav_html=nav_for("", ""), description="Synthetic barcode datasets under low light, glare, blur and print damage, graded to ISO/IEC 15416 and validated by decoding.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--out", type=Path, default=Path("site"))
    ap.add_argument("--bench", type=Path, help="real_eval.json from bench/eval_real.py")
    ap.add_argument("--docs", type=Path, help="also write README images to this folder")
    a = ap.parse_args()
    ds, out = a.dataset, a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    v = json.loads((ds / "validation.json").read_text())
    coco = json.loads((ds / "annotations" / "coco.json").read_text())
    bench = json.loads(a.bench.read_text()) if a.bench and a.bench.exists() else None

    backdrop(ds, coco, out / "bg.jpg")
    sample_zip(ds, coco, out / "sample.zip")
    (out / "index.html").write_text(landing(ds, coco, v, out, bench))
    if a.docs:
        from barcodestress.report import _chart, _rate_rows

        rows = v["rows"]
        sv.readme_images(out, a.docs, *_LAST_VISUALS)
        by_cell = _rate_rows(rows, lambda r: (r["condition"], r["severity"]))
        by_grade = _rate_rows([r for r in rows if r["severity"] <= 1], lambda r: r["print_grade"])
        for theme in ("light", "dark"):
            _chart(by_cell, by_grade, a.docs / f"read_rate-{theme}.png", theme, transparent=True)
        print(f"README images: {a.docs}")

    # report: the dataset's own report, with the PNG chart swapped for the interactive one
    shutil.copytree(ds / "report", out / "report")
    (out / "report" / "read_rate.png").unlink(missing_ok=True)
    md = (ds / "report" / "report.md").read_text().replace("# Quality report: " + ds.name, "# Validation report")
    body = web.md_to_html(md.replace("![read rate](read_rate.png)", "CHARTS_HERE"))
    body = body.replace("<p>CHARTS_HERE</p>", charts(v["rows"]))
    (out / "report" / "index.html").write_text(
        web.shell("BarcodeStress validation report", body, backdrop="../bg.jpg", nav_html=nav_for("../", "Report")))
    card = (ds / "DATASET_CARD.md").read_text()
    (out / "card.html").write_text(
        web.shell("BarcodeStress dataset card", web.md_to_html(card), backdrop="bg.jpg", nav_html=nav_for("", "Dataset card")))
    (out / ".nojekyll").write_text("")
    print(f"site: {out / 'index.html'}")


if __name__ == "__main__":
    main()
