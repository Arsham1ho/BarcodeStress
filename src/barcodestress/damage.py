"""Print and handling damage, calibrated to a target ISO print grade.

A damage *recipe* fixes every random choice (where the voids are, which way a
scratch runs, the shape of a tear). A severity s in [0, 1] then scales how much of
the recipe is applied, so for one recipe damage grows monotonically with s.
`damage_to_grade` searches s until the measured grade equals the target grade.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from . import grading
from .label import INK, PAPER, Label

KINDS = ("fade", "spread", "voids", "specks", "scratch", "smudge", "crumple", "tear")
_KIND_WEIGHTS = np.array([3, 2, 3, 2, 2, 2, 1.5, 1], dtype=float)
N_VOIDS, N_SPECKS, N_SCRATCH, N_SMUDGE = 80, 60, 10, 3


@dataclass
class Recipe:
    kinds: tuple[str, ...]
    u: dict[str, np.ndarray]


def make_recipe(rng: np.random.Generator) -> Recipe:
    k = int(rng.integers(1, 4))
    p = _KIND_WEIGHTS / _KIND_WEIGHTS.sum()
    kinds = tuple(sorted(str(x) for x in rng.choice(KINDS, size=k, replace=False, p=p)))
    u = {
        "voids": rng.random((N_VOIDS, 4)),
        "specks": rng.random((N_SPECKS, 3)),
        "scratch": rng.random((N_SCRATCH, 3)),
        "smudge": rng.random((N_SMUDGE, 3)),
        "fade": rng.random(1),
        "spread": rng.random(1),
        "crumple": rng.standard_normal((3, 6, 6)),
        "tear": rng.random(10),
    }
    return Recipe(kinds, u)


def _smooth_field(seed_grid: np.ndarray, h: int, w: int) -> np.ndarray:
    return cv2.resize(seed_grid.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)


def apply_damage(label: Label, recipe: Recipe, s: float) -> Label:
    out = label.copy()
    if s <= 0:
        return out
    refl = out.refl
    h, w = refl.shape
    x0, y0, x1, y1 = label.symbol_box
    qx0, qy0, qx1, qy1 = label.quiet_box
    x = label.x_px
    u = recipe.u
    kinds = recipe.kinds

    if "spread" in kinds:
        # bar width gain (ink spread) or loss; s = 1 is 0.45X per edge
        px = int(round(s * 0.45 * x))
        if px > 0:
            linear = label.sym.linear
            kernel = np.ones((1, 2 * px + 1) if linear else (2 * px + 1, 2 * px + 1), np.uint8)
            region = label.dark[qy0:qy1, qx0:qx1].astype(np.uint8)
            if u["spread"][0] < 0.75:
                new = cv2.dilate(region, kernel)
            else:
                new = cv2.erode(region, kernel)
            refl[qy0:qy1, qx0:qx1] = np.where(new > 0, INK, PAPER)

    if "voids" in kinds:
        # missing ink inside bars and dark modules
        mask = np.zeros((h, w), np.uint8)
        for ux, uy, ur, ua in u["voids"][: int(round(s * N_VOIDS))]:
            c = (int(x0 + ux * (x1 - x0)), int(y0 + uy * (y1 - y0)))
            r = max(1, int((0.2 + 0.6 * ur) * x * (0.6 + s)))
            cv2.ellipse(mask, c, (r, max(1, int(r * (0.4 + ua)))), 0, 0, 360, 1, -1)
        refl[(mask > 0) & label.dark] = PAPER * 0.97

    if "specks" in kinds:
        # stray ink in spaces and quiet zones
        mask = np.zeros((h, w), np.uint8)
        for ux, uy, ur in u["specks"][: int(round(s * N_SPECKS))]:
            c = (int(qx0 + ux * (qx1 - qx0)), int(qy0 + uy * (qy1 - qy0)))
            cv2.circle(mask, c, max(1, int((0.15 + 0.5 * ur) * x * (0.6 + s))), 1, -1)
        refl[(mask > 0) & ~label.dark] = INK * 1.5

    if "scratch" in kinds:
        # abrasion lines that remove ink
        mask = np.zeros((h, w), np.uint8)
        for ux, ua, ul in u["scratch"][: int(np.ceil(s * N_SCRATCH))]:
            cx, cy = x0 + ux * (x1 - x0), y0 + (0.2 + 0.6 * ul) * (y1 - y0)
            ang = (ua - 0.5) * np.pi * 0.6
            length = (x1 - x0) * (0.3 + 0.7 * ul)
            dx, dy = np.cos(ang) * length / 2, np.sin(ang) * length / 2
            thick = max(1, int(round(x * (0.2 + 0.5 * s))))
            cv2.line(mask, (int(cx - dx), int(cy - dy)), (int(cx + dx), int(cy + dy)), 1, thick)
        refl[(mask > 0) & label.dark] = PAPER * 0.92

    if "smudge" in kinds:
        # greasy dark blotches over the symbol
        yy, xx = np.mgrid[:h, :w].astype(np.float32)
        for ux, uy, ur in u["smudge"]:
            cx, cy = qx0 + ux * (qx1 - qx0), qy0 + uy * (qy1 - qy0)
            sig = (3 + 8 * ur) * x
            blob = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * sig**2))
            refl *= 1.0 - 0.75 * s * blob

    if "fade" in kinds:
        # worn or under-heated thermal print: ink moves toward the paper
        strength = 0.85 * s * (0.6 + 0.4 * u["fade"][0])
        refl[:] = PAPER - (PAPER - refl) * (1.0 - strength)

    if "crumple" in kinds:
        # wrinkles: small displacement plus shading along the folds
        f = u["crumple"]
        dx = _smooth_field(f[0], h, w) * s * 0.35 * x
        dy = _smooth_field(f[1], h, w) * s * 0.35 * x
        shade = np.abs(_smooth_field(f[2], h, w))
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        refl[:] = cv2.remap(refl, gx + dx, gy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        refl *= 1.0 - 0.35 * s * np.clip(shade, 0, 1.5)

    if "tear" in kinds:
        # a jagged piece torn from one edge of the label
        t = u["tear"]
        edge = int(t[0] * 4)
        depth = s * 0.5
        pos = 0.15 + 0.7 * t[1]
        width = 0.2 + 0.3 * t[2]
        pts = []
        n = 6
        for i in range(n + 1):
            a = pos - width / 2 + width * i / n
            d = depth * (np.sin(np.pi * i / n)) * (0.6 + 0.4 * t[3 + i % 7])
            pts.append((a, d))
        poly = []
        for a, d in pts:
            if edge == 0:
                poly.append((a * w, d * h))
            elif edge == 1:
                poly.append((a * w, h - d * h))
            elif edge == 2:
                poly.append((d * w, a * h))
            else:
                poly.append((w - d * w, a * h))
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [np.array(poly, np.int32)], 1)
        out.alpha[mask > 0] = 0.0

    np.clip(refl, 0.02, 0.95, out=refl)
    return out


@dataclass
class DamageResult:
    label: Label
    severity: float
    kinds: tuple[str, ...]
    target: str
    measured: grading.GradeResult
    attempts: int

    @property
    def hit(self) -> bool:
        return self.measured.grade == self.target


def damage_to_grade(
    label: Label, target: str, rng: np.random.Generator, steps: int = 21, max_recipes: int = 8
) -> DamageResult:
    """Damage `label` until its measured print grade equals `target`.

    For each recipe the severity grid 0..1 is graded and one severity whose grade
    matches is drawn at random. If a recipe never reaches the target grade another
    is drawn. If none do, the closest result is returned with `hit == False`.
    """
    order = grading.LETTERS.index(target)
    best: DamageResult | None = None
    grid = np.linspace(0.0, 1.0, steps)
    for attempt in range(1, max_recipes + 1):
        recipe = make_recipe(rng)
        hits = []
        for s in grid:
            if target != "A" and s == 0:
                continue
            dmg = apply_damage(label, recipe, float(s))
            g = grading.grade(dmg)
            res = DamageResult(dmg, float(s), recipe.kinds, target, g, attempt)
            if g.grade == target:
                hits.append(res)
            elif best is None or abs(grading.LETTERS.index(g.grade) - order) < abs(
                grading.LETTERS.index(best.measured.grade) - order
            ):
                best = res
            # past the target: more severity only lowers the grade further
            if grading.LETTERS.index(g.grade) < order and hits:
                break
        if hits:
            return hits[int(rng.integers(len(hits)))]
    assert best is not None
    return best
