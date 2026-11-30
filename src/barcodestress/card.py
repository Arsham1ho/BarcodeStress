"""Dataset card: what is in the dataset and how to rebuild it exactly."""

from __future__ import annotations

import subprocess
from collections import Counter
from importlib import metadata
from pathlib import Path

from . import __version__
from .template import Template

LIBS = ("numpy", "opencv-python-headless", "albumentations", "zxing-cpp", "pyyaml")


def library_versions() -> dict[str, str]:
    out = {}
    for lib in LIBS:
        try:
            out[lib] = metadata.version(lib)
        except metadata.PackageNotFoundError:
            out[lib] = "not installed"
    return out


def git_commit() -> str:
    try:
        here = Path(__file__).resolve().parent
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=here, capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=here, capture_output=True, text=True).stdout
        return sha.stdout.strip()[:12] + (" (uncommitted changes)" if dirty.strip() else "")
    except Exception:
        return "unknown"


def _table(rows: list[list], head: list[str]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def _bg(tpl: Template) -> str:
    folder, share = tpl.background_spec
    if folder is None:
        return "procedural surfaces"
    n = len(tpl.background_paths())
    return (f"{n} photos from `{folder}` (sha256 `{tpl.backgrounds_sha256()[:16]}`)"
            + (f", {share:.0%} procedural surfaces" if share else ""))


def write_card(tpl: Template, records: list[dict], manifest: dict, out: Path) -> None:
    n = len(records)
    sym = Counter(r["symbology"] for r in records)
    cells = Counter((r["condition"], r["severity"]) for r in records)
    target = Counter(r["print_grade_target"] for r in records)
    measured = Counter(r["print_grade"] for r in records)
    hit = sum(r["print_grade"] == r["print_grade_target"] for r in records)
    damage = Counter(k for r in records for k in r["damage_kinds"])
    libs = library_versions()
    mp = [r["module_px"] for r in records]

    text = f"""# Dataset card: {tpl.name}

{tpl.raw.get("description", "").strip()}

| | |
|---|---|
| Images | {n} ({tpl["image_size"][0]}x{tpl["image_size"][1]} JPEG) |
| Annotations | one symbol per image: COCO `annotations/coco.json` (bbox + polygon), YOLO `labels/` |
| Template | `{tpl.name}` version {tpl.version}, sha256 `{tpl.sha256[:16]}` |
| Seed | {tpl["seed"]} |
| Generator | barcodestress {__version__}, commit {git_commit()} |
| Libraries | {", ".join(f"{k} {v}" for k, v in libs.items())} |
| Backgrounds | {_bg(tpl)} |
| Module size in frame | {min(mp):.2f} to {max(mp):.2f} px |
| Manifest sha256 | `{manifest["sha256"]}` |

## Rebuild

```
barcodestress generate template.yaml --out rebuilt
barcodestress verify .
```

`template.yaml` in this folder is the exact template used, seed and count
included. Each image has its own random stream (seed, image index), so the result
does not depend on the number of workers. `verify` regenerates every image and
compares SHA-256 hashes with `manifest.json`; the same library versions give
byte-identical files.

## Symbologies

{_table([[k, v, f"{v / n:.1%}"] for k, v in sorted(sym.items())], ["symbology", "images", "share"])}

Quiet zones follow GS1 (EAN-13 11X left / 7X right, Code 128 10X) and ISO/IEC
18004 (QR 4X) and 16022 (Data Matrix 1X).

## Capture conditions

{_table([[c, s, v] for (c, s), v in sorted(cells.items())], ["condition", "severity", "images"])}

## Print quality

Every label is damaged until its measured grade equals the target grade
(ISO/IEC 15416 for linear symbols, a simplified ISO/IEC 15415-style grade for 2D,
see `grading.py`). The grade is measured on the flat label before it is put in
the scene, so it describes the print, not the photo.

{_table([[g, target.get(g, 0), measured.get(g, 0)] for g in "ABCDF"], ["grade", "target", "measured"])}

Measured grade equals target for {hit} of {n} labels ({hit / n:.1%}); the rest
keep the closest grade reached and carry both values.

Damage kinds used: {", ".join(f"{k} {v}" for k, v in damage.most_common()) or "none"}.

## Per-image attributes

Each COCO image has `attributes`: symbology, payload, condition, severity and
its parameters, print grade target and measured with the ISO parameters
(SC, Rmin, ECmin, MOD, Defects), damage kinds and severity, module size in
pixels, roll and tilt, background and JPEG quality.

## Known limits

- Synthetic: printed paper labels only, no direct part marks, no screens.
- The ISO grade leaves out Decodability (1D) and unused error correction,
  grid and axial non-uniformity (2D).
- Glare and blur are image-space models, not rendered optics.
"""
    (out / "DATASET_CARD.md").write_text(text)
