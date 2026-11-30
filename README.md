# BarcodeStress

**Synthetic barcode and QR datasets for the conditions where scanning fails.**
Low light, glare, motion blur, steep angles and damaged print, with every label
graded to ISO/IEC 15416, every image annotated and decoded, and every dataset
rebuilt byte for byte from its seed.

[![ci](https://github.com/Arsham1ho/BarcodeStress/actions/workflows/ci.yml/badge.svg)](https://github.com/Arsham1ho/BarcodeStress/actions/workflows/ci.yml)
[![pages](https://github.com/Arsham1ho/BarcodeStress/actions/workflows/pages.yml/badge.svg)](https://arsham1ho.github.io/BarcodeStress/)
![python](https://img.shields.io/badge/python-3.12-3776ab)
[![licence](https://img.shields.io/badge/licence-MIT-informational)](LICENSE)

**[Live results, interactive charts and a 48-image sample →](https://arsham1ho.github.io/BarcodeStress/)**

![Eight frames from the dataset: clean, low light, glare, motion blur and steep tilt on wood, fabric and generated surfaces](docs/samples.jpg)

## Contents

- [Quick start](#quick-start)
- [One label, every condition](#one-label-every-condition)
- [How an image is made](#how-an-image-is-made)
- [Print grade: ISO/IEC 15416](#print-grade-isoiec-15416)
- [Results](#results-retail-stress-1000-images-seed-7)
- [Validation](#validation)
- [Sim-to-real benchmark](#sim-to-real-benchmark)
- [Templates](#templates) · [CLI](#cli) · [Project layout](#project-layout) · [Limits](#limits)

## Quick start

```bash
git clone https://github.com/Arsham1ho/BarcodeStress && cd BarcodeStress
uv sync
uv run barcodestress generate templates/retail-stress.yaml --out data/retail --count 1000
uv run barcodestress validate data/retail   # decode every image, write report/index.html
uv run barcodestress verify data/retail     # rebuild from the seed, compare SHA-256 of every file
```

A dataset folder holds:

| path | what |
|---|---|
| `images/000000.jpg` ... | 960x720 JPEG frames |
| `annotations/coco.json` | bbox, polygon and payload, plus per-image attributes |
| `labels/*.txt`, `data.yaml` | YOLO boxes, ready for ultralytics |
| `template.yaml` | the exact template, seed and count used |
| `manifest.json` | SHA-256 of every file |
| `DATASET_CARD.md` | contents, versions, grade distribution, how to rebuild |
| `validation.json`, `report/` | written by `validate` |

## One label, every condition

The same EAN-13, pose and surface, with only the capture changed. Each dot is a
real zxing-cpp decode of that frame: green read, red not read.

![The same label clean, in low light, under glare, with motion blur and at a steep tilt](docs/explorer.jpg)

| condition | severity 1 | 2 | 3 |
|---|---|---|---|
| low_light | 40% exposure | 20% | 9% |
| glare (hotspot radius, peak gain) | 15% of symbol, 0.6 | 30%, 1.2 | 50%, 2.5 |
| motion_blur, across the bars | 0.6 modules | 1.2 | 2 |
| perspective (tilt) | 25 degrees | 45 | 60 |

Low light is simulated on the sensor: Poisson shot noise, read noise, then auto
gain that amplifies both. Conditions are assigned in turn, so every condition and
severity gets the same number of images.

## How an image is made

![Pipeline: symbol, damage, scene, capture, annotate](docs/pipeline.jpg)

1. **Symbol.** EAN-13 (valid GS1 check digit), Code 128, QR (GS1 Digital Link URI)
   or Data Matrix, drawn from the zxing-cpp encoder at one pixel per module, so the
   module grid is exact. Quiet zones follow GS1 (EAN-13 11X left and 7X right,
   Code 128 10X) and ISO/IEC 18004 / 16022 (QR 4X, Data Matrix 1X).
2. **Damage to a target grade.** Each label draws a recipe (fading, ink spread,
   voids, specks, scratches, smudges, crumples, a torn edge) and the generator
   raises its severity until the **measured** grade equals the target.
3. **Scene.** The label is placed in 3D on a background: 33 CC0 surface photos
   from [Poly Haven](https://polyhaven.com) (wood, fabric, leather, metal,
   concrete, tiles) and, for 30% of images, generated cardboard, shelf, plastic
   and fabric. Contact shadow, uneven light, vignetting.
4. **Capture.** One condition from the table above, then gamma, ISO colour noise in
   low light (albumentations) and JPEG at quality 80 to 95.
5. **Annotate.** The symbol's corners go through the same homography as the
   pixels, so the polygon and box are exact.

## Print grade: ISO/IEC 15416

![The same label at grades A, B, C, D and F with symbol contrast, modulation and defects](docs/grades.jpg)

`grading.py` grades the flat label the way a verifier does: ten scan reflectance
profiles across the bar height, a synthetic 0.8X aperture, and per profile Decode,
Rmin, Symbol Contrast, ECmin, Modulation and Defects. The scan grade is the worst
parameter and the symbol grade is the mean of the ten. Tests pin the behaviour: a
void of 1 px in a 6 px module is averaged down by the aperture (grade C), 2 px
fails Defects (grade F) while still decoding, and 4 px splits the bar and fails
Decode.

Not implemented: Decodability. QR and Data Matrix get a simplified ISO/IEC
15415-style grade (Decode, Symbol Contrast, module Modulation) without unused
error correction or grid non-uniformity.

## Results: retail-stress, 1,000 images, seed 7

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/read_rate-dark.png">
  <img alt="Read rate by capture condition and severity, and by measured print grade" src="docs/read_rate-light.png">
</picture>

zxing-cpp read 496 of 1,000 frames. 992 of 1,000 labels hit their target grade.

| condition | severity 1 | 2 | 3 |
|---|---|---|---|
| clean (severity 0) | 88% | | |
| motion_blur | 79% | 60% | 0% |
| perspective | 79% | 83% | 51% |
| glare | 62% | 14% | 0% |
| low_light | 52% | 43% | 32% |

Read rate by measured print grade, clean and severity 1 captures only:
**A 85%, B 82%, C 76%, D 67%, F 33%.** The grade measured on the flat label
predicts what a decoder reads in the photo. Each cell is about 77 images, so a
rate is good to about plus or minus 10 points; every 95% Wilson interval is in
the [report](https://arsham1ho.github.io/BarcodeStress/report/).

What the validation found:

- **Five misreads, all EAN-13.** Three under glare decoded as a **UPC-E** read out
  of part of the bars. Two (low light, 60 degree tilt) decoded as a different
  EAN-13 that still passed its check digit. A single check digit does not stop a
  short-scan or substitution misread.
- **56 washed-out symbols.** At glare severity 3 the whole symbol can clip to
  white, so the image annotates a barcode nothing of which is visible. They are
  flagged `symbol_washed_out` and `bench/train.py` leaves them out of training.
- **44 suspects**: not read with grade A to C in a clean or mild capture, listed in
  `report/suspects.csv` with a sample grid for a person to check.

## Validation

`validate` decodes every frame and sorts it:

| status | meaning |
|---|---|
| `read` | the annotated payload was decoded, and the decoder's position lies on the annotation (otherwise `box_drift`) |
| `by_design` | not read, with a print grade or condition expected to stop a reader |
| `suspect` | not read although grade is A to C, the capture is clean or severity 1 and modules are at least 2 px |
| `generator_bug` | the label did not grade A before any damage was added |

It also reports misreads and other symbologies decoded, washed-out symbols,
exact and near duplicates (a 256-bit difference hash of the symbol crop),
symbology balance against the template, boxes outside the frame, and COCO and
YOLO agreement. It exits non-zero on generator bugs, bad annotations or
duplicates, which is what CI checks.

## Sim-to-real benchmark

`bench/` trains a YOLOv8n detector on synthetic images only and tests it on 150
real camera-phone photos of product barcodes (ArTe-Lab collection, CC BY 3.0)
that it never saw. Each photo's condition is measured from its pixels.

**mAP50 0.952, mAP50-95 0.776.**

| condition | photos | barcode found | read, full frame | read, frame or detector crop |
|---|--:|--:|--:|--:|
| clean | 45 | 91% | 87% | 87% |
| glare | 25 | 100% | 72% | 76% |
| low light | 27 | 81% | 70% | 70% |
| angle or curve | 16 | 94% | 50% | 75% |
| blur | 37 | 82% | 24% | 30% |

On the 43 photos whose digits are known, the decoder read 34
correctly and misread 2 (a valid check digit, the wrong number). Blur is
where reading fails: the detector still finds the barcode, but neither the full
frame nor the crop decodes. Model: YOLOv8n, 30 epochs at 512 px on 2,550 synthetic images (data/train-3k, seed 101, washed-out symbols excluded); no real photos in training. Results:
[bench/results/real_eval.md](bench/results/real_eval.md); capture protocol and
commands: [bench/README.md](bench/README.md).

## Templates

```yaml
name: retail-stress
version: 1
seed: 7
count: 1000
image_size: [960, 720]
backgrounds: {photos: backgrounds/polyhaven, procedural: 0.3}   # or `procedural`
symbologies: {ean13: 0.35, code128: 0.25, qr: 0.25, datamatrix: 0.15}
label: {x_px: [4, 6], human_readable: true}
module_px: [1.8, 4.0]            # module size in the frame, pixels
roll_deg: 20
print_grades: {A: 0.3, B: 0.2, C: 0.2, D: 0.15, F: 0.15}
conditions:
  clean: [0]
  low_light: [1, 2, 3]
  glare: [1, 2, 3]
  motion_blur: [1, 2, 3]
  perspective: [1, 2, 3]
```

Each image has its own random stream from (seed, index), so the output does not
depend on worker count or order, and `verify` checks it. Bump `version` when you
change anything that affects pixels; the card also records a hash of the template
and of the background photos.

## CLI

| command | does |
|---|---|
| `barcodestress generate TEMPLATE --out DIR [--count N] [--seed S]` | build a dataset |
| `barcodestress validate DIR` | decode every image, run the checks, write `report/` |
| `barcodestress report DIR` | rebuild the report from `validation.json` |
| `barcodestress verify DIR` | regenerate and compare every file hash with `manifest.json` |
| `barcodestress autolabel PHOTOS --out DIR` | propose YOLO boxes for real photos by decoding them |

## Project layout

```
src/barcodestress/
  symbology.py   payloads, GS1 check digits, quiet zones, module grids
  label.py       the printed label in reflectance units
  grading.py     ISO/IEC 15416 scan profile grading (and simplified 15415 for 2D)
  damage.py      damage recipes and the search for a target grade
  scene.py       backgrounds, 3D placement, capture conditions, camera output
  generate.py    images, COCO, YOLO, manifest
  validate.py    decoding and dataset checks
  report.py      Markdown and HTML report
  card.py        the dataset card
  web.py         the site's styles and SVG charts
bench/           YOLOv8 training and the real-photo test
scripts/         background fetcher, site builder and its images
templates/       dataset templates
site/            the GitHub Pages site (built by scripts/build_site.py)
```

## Development

```bash
uv run pytest -q
uv run python scripts/build_site.py data/retail-stress-1k --out site --docs docs   # site and README images
```

CI runs the tests, generates 60 images, validates them, rebuilds them to compare
hashes, and uploads the report. Pushing `site/` deploys the page.

## Limits

- Printed paper labels only: no direct part marks, no screens.
- The ISO grade leaves out Decodability (1D) and unused error correction, grid and
  axial non-uniformity (2D).
- Glare and blur are image-space models, not rendered optics.

## Related

[LabelLens](https://github.com/Arsham1ho/LabelLens) audits detection datasets for
wrong labels. Its benchmark injects errors into a BarcodeStress dataset, and its
detector check uses the YOLOv8n trained here.

## Licence

MIT. Background photos in `backgrounds/polyhaven` are CC0 from Poly Haven; see
`backgrounds/polyhaven/SOURCES.csv`. The real test photos in
`bench/real/artelab-150` are from the ArTe-Lab 1D barcode collection, CC BY 3.0;
see its `SOURCES.md`.
