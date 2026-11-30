"""Print-quality grading of a flat label.

Linear symbols (EAN-13, Code 128) follow the ISO/IEC 15416 method: ten scan
reflectance profiles (SRPs) through the bar height, a synthetic aperture of 0.8X,
and per-profile grades for Decode, Rmin, Symbol Contrast, ECmin, Modulation and
Defects. The scan grade is the lowest parameter grade; the symbol grade is the
mean of the scan grades.

Not implemented: Decodability (the reference decode's element-width margin).
Bar width gain is still caught through Decode, but a symbol whose only fault is
marginal element widths can be graded higher than a verifier would grade it.

2D symbols (QR, Data Matrix) get a simplified ISO/IEC 15415-style grade:
Decode, Symbol Contrast (top and bottom 10% of module-centre reflectances) and
Modulation (5th percentile of each module's distance from the global threshold).
Unused error correction, axial and grid non-uniformity and fixed pattern damage
are not graded.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np
import zxingcpp

from .label import Label

LETTERS = "FDCBA"  # index = numeric grade
BACKING = 0.25  # reflectance seen through a torn label during grading


def letter(value: float) -> str:
    """ISO 15416 symbol grade letter from a numeric grade (A >= 3.5, B >= 2.5 ...)."""
    if value >= 3.5:
        return "A"
    if value >= 2.5:
        return "B"
    if value >= 1.5:
        return "C"
    if value >= 0.5:
        return "D"
    return "F"


def _at_least(value: float, a: float, b: float, c: float, d: float) -> int:
    for g, t in zip((4, 3, 2, 1), (a, b, c, d)):
        if value >= t:
            return g
    return 0


def _at_most(value: float, a: float, b: float, c: float, d: float) -> int:
    for g, t in zip((4, 3, 2, 1), (a, b, c, d)):
        if value <= t:
            return g
    return 0


@dataclass
class GradeResult:
    grade: str
    value: float
    params: dict[str, float] = field(default_factory=dict)
    scans: list[dict[str, float]] = field(default_factory=list)


def _aperture(refl: np.ndarray, x_px: int) -> np.ndarray:
    d = max(1.0, 0.8 * x_px)
    k = int(np.ceil(d)) | 1
    yy, xx = np.mgrid[:k, :k] - (k - 1) / 2
    disk = ((xx**2 + yy**2) <= (d / 2) ** 2 + 1e-6).astype(np.float32)
    disk /= disk.sum()
    return cv2.filter2D(refl, -1, disk, borderType=cv2.BORDER_REPLICATE)


def effective_reflectance(label: Label) -> np.ndarray:
    return (label.refl * label.alpha + BACKING * (1.0 - label.alpha)).astype(np.float32)


def _ern(p: np.ndarray, space: bool) -> float:
    """Element reflectance non-uniformity: the deepest valley (space) or highest
    peak (bar) between two extremes inside one element."""
    q = p if space else -p
    if q.size < 3:
        return 0.0
    left = np.maximum.accumulate(q)
    right = np.maximum.accumulate(q[::-1])[::-1]
    return float((np.minimum(left, right) - q).max())


def _decode_strip(row: np.ndarray, gt: float, label: Label) -> bool:
    binary = np.where(row >= gt, 255, 0).astype(np.uint8)
    strip = np.tile(binary, (24, 1))
    strip = np.pad(strip, ((8, 8), (16, 16)), mode="edge")
    try:
        res = zxingcpp.read_barcodes(
            strip, formats=label.sym.fmt, try_rotate=False, try_downscale=False, try_invert=False
        )
    except Exception:
        return False
    return any(r.text == label.payload for r in res)


def grade_scan(row: np.ndarray, label: Label) -> dict[str, float]:
    rmax, rmin = float(row.max()), float(row.min())
    sc = rmax - rmin
    out = {"rmax": rmax, "rmin": rmin, "sc": sc}
    gt = rmin + sc / 2
    light = row >= gt
    # run lengths of light / dark elements
    edges = np.flatnonzero(np.diff(light.astype(np.int8))) + 1
    bounds = np.concatenate(([0], edges, [row.size]))
    runs = [(int(bounds[i]), int(bounds[i + 1]), bool(light[bounds[i]])) for i in range(len(bounds) - 1)]

    decoded = sc > 0.02 and len(runs) >= 3 and _decode_strip(row, gt, label)
    ec = []
    ern = []
    for i, (a, b, is_space) in enumerate(runs):
        seg = row[a:b]
        ern.append(_ern(seg, is_space))
        if i + 1 < len(runs):
            na, nb, _ = runs[i + 1]
            nseg = row[na:nb]
            hi = seg.max() if is_space else nseg.max()
            lo = nseg.min() if is_space else seg.min()
            ec.append(float(hi - lo))
    ecmin = min(ec) if ec else 0.0
    mod = ecmin / sc if sc > 1e-6 else 0.0
    defects = max(ern) / sc if sc > 1e-6 and ern else 1.0

    g = {
        "decode": 4 if decoded else 0,
        "rmin": 4 if rmin <= 0.5 * rmax else 0,
        "sc": _at_least(sc, 0.70, 0.55, 0.40, 0.20),
        "ecmin": 4 if ecmin >= 0.15 else 0,
        "mod": _at_least(mod, 0.70, 0.60, 0.50, 0.40),
        "defects": _at_most(defects, 0.15, 0.20, 0.25, 0.30),
    }
    out.update({"ecmin": ecmin, "mod": mod, "defects": defects})
    out.update({f"g_{k}": float(v) for k, v in g.items()})
    out["grade"] = float(min(g.values()))
    return out


def grade_linear(label: Label, n_scans: int = 10) -> GradeResult:
    refl = _aperture(effective_reflectance(label), label.x_px)
    qx0, _, qx1, _ = label.quiet_box
    _, y0, _, y1 = label.symbol_box
    h = y1 - y0
    ys = [int(y0 + (0.1 + 0.8 * k / (n_scans - 1)) * h) for k in range(n_scans)]
    scans = [grade_scan(refl[y, qx0:qx1], label) for y in ys]
    value = float(np.mean([s["grade"] for s in scans]))
    keys = ["sc", "rmin", "ecmin", "mod", "defects"]
    params = {k: float(np.mean([s[k] for s in scans])) for k in keys}
    params["decode_rate"] = float(np.mean([s["g_decode"] > 0 for s in scans]))
    return GradeResult(letter(value), value, params, scans)


def grade_2d(label: Label) -> GradeResult:
    refl = _aperture(effective_reflectance(label), label.x_px)
    x0, y0, x1, y1 = label.symbol_box
    rows, cols = label.modules.shape
    x = label.x_px
    # module centres, plus a one-module ring of quiet zone that must read light
    rr = np.arange(-1, rows + 1)
    cc = np.arange(-1, cols + 1)
    cy = np.clip((y0 + (rr + 0.5) * x).astype(int), 0, refl.shape[0] - 1)
    cx = np.clip((x0 + (cc + 0.5) * x).astype(int), 0, refl.shape[1] - 1)
    samples = refl[np.ix_(cy, cx)]
    intended = np.zeros_like(samples, dtype=bool)
    intended[1:-1, 1:-1] = label.modules

    flat = np.sort(samples.ravel())
    n10 = max(1, flat.size // 10)
    hi, lo = float(flat[-n10:].mean()), float(flat[:n10].mean())
    sc = hi - lo
    gt = lo + sc / 2
    margin = np.where(intended, gt - samples, samples - gt) / max(sc / 2, 1e-6)
    margin = np.clip(margin, 0.0, 1.0)  # a module on the wrong side of GT counts as 0
    mod = float(np.percentile(margin, 5))
    flipped = float((margin <= 0).mean())

    qx0, qy0, qx1, qy1 = label.quiet_box
    crop = np.clip(refl[qy0:qy1, qx0:qx1] * 255, 0, 255).astype(np.uint8)
    crop = np.pad(crop, 4 * x, mode="edge")
    try:
        res = zxingcpp.read_barcodes(crop, formats=label.sym.fmt, try_downscale=False)
        decoded = any(r.text == label.payload for r in res)
    except Exception:
        decoded = False

    g = {
        "decode": 4 if decoded else 0,
        "sc": _at_least(sc, 0.70, 0.55, 0.40, 0.20),
        "mod": _at_least(mod, 0.50, 0.40, 0.30, 0.20),
    }
    value = float(min(g.values()))
    params = {"sc": sc, "mod": mod, "flipped_modules": flipped, "decode_rate": float(decoded)}
    params.update({f"g_{k}": float(v) for k, v in g.items()})
    return GradeResult(letter(value), value, params, [])


def grade(label: Label) -> GradeResult:
    return grade_linear(label) if label.sym.linear else grade_2d(label)
