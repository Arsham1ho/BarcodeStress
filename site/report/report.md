# Quality report: retail-stress-1k

1000 images. zxing-cpp read 496 (50%).

| status | images |
|---|---|
| read | 496 |
| by_design | 460 |
| suspect | 44 |
| generator_bug | 0 |

`suspect`: not read although print grade is A to C, the condition is clean or
severity 1, and modules are at least 2 px. `by_design`: not read, with a grade or
condition expected to stop a reader.

## Checks

| check | count |
|---|---|
| Generator bugs (flat label not grade A before damage) | 0 |
| Misreads (a different valid code of the same symbology) | 2 |
| Another symbology decoded | 3 |
| Box drift (decoded position off the annotation) | 0 |
| Annotations outside the frame or degenerate | 0 |
| COCO / YOLO disagreements | 0 |
| Symbol washed out (annotated, >= 90% of its box clipped) | 56 |
| Exact duplicate images | 0 |
| Near duplicates (symbol dHash distance <= 6 of 256 bits) | 0 |
| Symbologies off their template weight (|z| >= 3) | 0 |

![read rate](read_rate.png)

## By condition and severity

| condition | severity | images | read | read rate | 95% CI |
|---|---|---|---|---|---|
| clean | 0 | 77 | 68 | 88% | 79% to 94% |
| glare | 1 | 77 | 48 | 62% | 51% to 72% |
| glare | 2 | 77 | 11 | 14% | 8% to 24% |
| glare | 3 | 77 | 0 | 0% | 0% to 5% |
| low_light | 1 | 77 | 40 | 52% | 41% to 63% |
| low_light | 2 | 77 | 33 | 43% | 32% to 54% |
| low_light | 3 | 77 | 25 | 32% | 23% to 44% |
| motion_blur | 1 | 77 | 61 | 79% | 69% to 87% |
| motion_blur | 2 | 77 | 46 | 60% | 49% to 70% |
| motion_blur | 3 | 77 | 0 | 0% | 0% to 5% |
| perspective | 1 | 77 | 61 | 79% | 69% to 87% |
| perspective | 2 | 77 | 64 | 83% | 73% to 90% |
| perspective | 3 | 76 | 39 | 51% | 40% to 62% |

## By print grade (ISO/IEC 15416, measured on the flat label)

| grade | images | read | read rate | 95% CI |
|---|---|---|---|---|
| A | 316 | 189 | 60% | 54% to 65% |
| B | 184 | 102 | 55% | 48% to 62% |
| C | 194 | 93 | 48% | 41% to 55% |
| D | 164 | 85 | 52% | 44% to 59% |
| F | 142 | 27 | 19% | 13% to 26% |

Only clean and severity 1 captures, so the print grade is the main obstacle:

| grade | images | read | read rate | 95% CI |
|---|---|---|---|---|
| A | 124 | 105 | 85% | 77% to 90% |
| B | 66 | 54 | 82% | 71% to 89% |
| C | 66 | 50 | 76% | 64% to 84% |
| D | 78 | 52 | 67% | 56% to 76% |
| F | 51 | 17 | 33% | 22% to 47% |

## By symbology

| symbology | images | read | read rate | 95% CI |
|---|---|---|---|---|
| code128 | 261 | 105 | 40% | 34% to 46% |
| datamatrix | 140 | 68 | 49% | 40% to 57% |
| ean13 | 351 | 219 | 62% | 57% to 67% |
| qr | 248 | 104 | 42% | 36% to 48% |

| symbology | condition | images | read | read rate | 95% CI |
|---|---|---|---|---|---|
| code128 | clean | 26 | 25 | 96% | 81% to 99% |
| code128 | glare | 52 | 10 | 19% | 11% to 32% |
| code128 | low_light | 63 | 8 | 13% | 7% to 23% |
| code128 | motion_blur | 62 | 27 | 44% | 32% to 56% |
| code128 | perspective | 58 | 35 | 60% | 47% to 72% |
| datamatrix | clean | 12 | 10 | 83% | 55% to 95% |
| datamatrix | glare | 33 | 4 | 12% | 5% to 27% |
| datamatrix | low_light | 36 | 22 | 61% | 45% to 75% |
| datamatrix | motion_blur | 31 | 12 | 39% | 24% to 56% |
| datamatrix | perspective | 28 | 20 | 71% | 53% to 85% |
| ean13 | clean | 20 | 18 | 90% | 70% to 97% |
| ean13 | glare | 84 | 36 | 43% | 33% to 54% |
| ean13 | low_light | 72 | 36 | 50% | 39% to 61% |
| ean13 | motion_blur | 80 | 44 | 55% | 44% to 65% |
| ean13 | perspective | 95 | 85 | 89% | 82% to 94% |
| qr | clean | 19 | 15 | 79% | 57% to 91% |
| qr | glare | 62 | 9 | 15% | 8% to 25% |
| qr | low_light | 60 | 32 | 53% | 41% to 65% |
| qr | motion_blur | 58 | 24 | 41% | 30% to 54% |
| qr | perspective | 49 | 24 | 49% | 36% to 63% |

## Samples

Green border: read. Red: not read. Caption: symbology, print grade, severity, module size in pixels.

### clean

![clean](grid_clean.jpg)

### low light

![low_light](grid_low_light.jpg)

### glare

![glare](grid_glare.jpg)

### motion blur

![motion_blur](grid_motion_blur.jpg)

### perspective

![perspective](grid_perspective.jpg)

### Suspects and problems

![suspects](grid_suspects.jpg)

Full list: `suspects.csv`.
