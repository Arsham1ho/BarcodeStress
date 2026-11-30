# BarcodeStress

Synthetic barcode and QR datasets for the conditions where scanning fails: low
light, glare, motion blur, steep angles and damaged labels. Every image is
annotated automatically, every label's print quality is measured to ISO/IEC
15416 grades A to F, every image is decoded to report what still reads, and any
dataset can be rebuilt byte for byte from its seed.

![samples](docs/samples.jpg)

## Quick start

```
uv sync
uv run barcodestress generate templates/retail-stress.yaml --out data/retail --count 1000
uv run barcodestress validate data/retail      # decode every image, write report/index.html
uv run barcodestress verify data/retail        # rebuild from the seed, compare SHA-256 of every file
```

A dataset folder holds:

```
images/000000.jpg ...      960x720 JPEG frames
annotations/coco.json      bbox + polygon + payload, and per-image attributes
labels/000000.txt ...      YOLO boxes, data.yaml
template.yaml              the exact template, seed and count used
manifest.json              SHA-256 of every file
DATASET_CARD.md            contents, versions, grade distribution, how to rebuild
validation.json, report/   after `validate`
```

## How an image is made

1. **Symbol.** EAN-13 (valid GS1 check digit), Code 128, QR (GS1 Digital Link
   URI) or Data Matrix, drawn from the zxing-cpp encoder at one pixel per module
   and scaled up, so the module grid is exact. Quiet zones follow GS1 (EAN-13 11X
   left and 7X right, Code 128 10X) and ISO/IEC 18004 / 16022 (QR 4X, Data Matrix 1X).
2. **Print damage to a target grade.** The template sets a mix of grades
   (`print_grades: {A: 0.3, ... F: 0.15}`). Each label draws a damage recipe:
   faded print, ink spread, voids, specks, scratches, smudges, crumpling, a torn
   edge. The generator then searches the recipe's severity until the **measured**
   grade equals the target (see below). Labels that never reach it keep both values.
3. **Scene.** The label is placed in 3D (roll, tilt about a random axis, a
   60 degree field of view) on a background: 33 CC0 surface photos from Poly
   Haven (wood, fabric, leather, metal, concrete, tiles; `scripts/fetch_backgrounds.py`)
   and, for 30% of images, generated cardboard, shelf, plastic and fabric, with a contact shadow,
   uneven light and vignetting. The symbol's four corners go through the same
   homography, so the annotation is exact.
4. **Capture condition**, one per image, severity 1 to 3:

   | condition | 1 | 2 | 3 |
   |---|---|---|---|
   | low_light | 40% exposure | 20% | 9% |
   | glare (hotspot radius, peak gain) | 15% of symbol, 0.6 | 30%, 1.2 | 50%, 2.5 |
   | motion_blur (across the bars) | 0.6 modules | 1.2 | 2 |
   | perspective (tilt) | 25 degrees | 45 | 60 |

   Low light is simulated on the sensor: Poisson shot noise, read noise, then
   auto gain that amplifies both. Conditions are assigned in turn, so every
   condition and severity gets the same number of images.
5. **Camera output.** Gamma, ISO colour noise in low light (albumentations), JPEG
   at quality 80 to 95.

## Print grade: ISO/IEC 15416

`grading.py` grades the flat label (before the scene) the way a verifier does:
ten scan reflectance profiles across the bar height, a synthetic 0.8X aperture,
and per profile Decode, Rmin, Symbol Contrast, ECmin, Modulation and Defects
(element reflectance non-uniformity). The scan grade is the worst parameter; the
symbol grade is the mean of the ten. Tests pin the behaviour, for example that
a void of 1 px in a 6 px module is averaged down by the aperture (grade C), 2 px
fails Defects (grade F) while still decoding, and 4 px splits the bar and fails
Decode.

Not implemented: Decodability. 2D symbols get a simplified ISO/IEC 15415-style
grade (Decode, Symbol Contrast, module Modulation) without unused error
correction or grid non-uniformity.

## Validation

`validate` decodes every frame with zxing-cpp and sorts each image into:

- **read**: the annotated payload was decoded, and the decoder's position lies on
  the annotation (otherwise `box_drift`).
- **by_design**: not read, with a print grade or condition expected to stop a reader.
- **suspect**: not read although grade is A to C, the capture is clean or
  severity 1 and modules are at least 2 px. These go to `suspects.csv` and a
  sample grid for a person to look at.
- **generator_bug**: the label did not grade A before any damage was added.

It also reports **misreads** (a different valid code of the same symbology) and
**other codes** (for example a UPC-E read out of part of an EAN-13), and checks
exact and near duplicate images (a 256-bit difference hash of the symbol crop),
symbology balance against the template, boxes outside the frame, and that YOLO
and COCO agree. It exits non-zero on generator bugs, bad annotations or
duplicates.

## Results: retail-stress, 1,000 images, seed 7

Live page with the full report, dataset card and a 48-image sample:
**https://arsham1ho.github.io/BarcodeStress/**

Measured print grade equal to the target for 992 of 1,000 labels. Validation:
0 generator bugs, 0 boxes off the decoded symbol, 0 duplicates, 0 COCO and YOLO
disagreements, symbology mix within 3 sigma of the template. zxing-cpp read 496
of 1,000 frames.

![read rate](docs/read_rate.png)

| condition | severity 1 | 2 | 3 |
|---|---|---|---|
| clean (severity 0) | 88% | | |
| motion_blur | 79% | 60% | 0% |
| perspective | 79% | 83% | 51% |
| glare | 62% | 14% | 0% |
| low_light | 52% | 43% | 32% |

Read rate by measured print grade, clean and severity 1 captures only:
A 85%, B 82%, C 76%, D 67%, F 33%. The grade measured on the flat label
predicts what a decoder can read in a photo.

What the validation found:

- **Five misreads, all EAN-13.** Three under glare decoded as a **UPC-E**: the
  decoder read a short symbol out of part of the bars. Two (low light, 60 degree
  tilt) decoded as a different EAN-13 that still passed its check digit. A single
  check digit does not stop a short-scan or substitution misread.
- **56 washed-out symbols.** At glare severity 3 the whole symbol can clip to
  white, so the image annotates a barcode nothing of which is visible. They are
  flagged `symbol_washed_out`, and `bench/train.py` leaves them out of training
  by default.
- **44 suspects**: not read with grade A to C in a clean or mild capture, listed
  in `report/suspects.csv` with a sample grid.
- Glare is the hardest condition at severity 2 and up; a decoder recovers well
  from a 45 degree tilt but not from 60.

Each cell is 77 images, so a read rate is good to about plus or minus 10 points
(95% Wilson intervals are in the report).

## Sim-to-real

`bench/` trains a YOLOv8n detector on synthetic images only and tests it on real
phone photos of product barcodes, per condition: mAP, detection recall, and the
decode rate on the full frame against the detector's crops. `barcodestress
autolabel` proposes boxes for the real photos by decoding them. See
[bench/README.md](bench/README.md) for the capture protocol.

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
depend on worker count or order, and `verify` checks it. Change anything that
affects pixels and bump `version`; the card records a hash of the template too.

## Development

```
uv run pytest -q
```

CI runs the tests, then generates 60 images, validates them and rebuilds them to
compare hashes, and uploads the report.
