"""A printed label in reflectance units (0 = black, 1 = perfect white)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from .symbology import Symbology, module_matrix

PAPER = 0.88  # reflectance of thermal label stock
INK = 0.04  # reflectance of black thermal print


@dataclass
class Label:
    sym: Symbology
    payload: str
    x_px: int  # module size in label pixels
    refl: np.ndarray  # float32 HxW reflectance
    alpha: np.ndarray  # float32 HxW, 0 where the label is torn away
    dark: np.ndarray  # bool HxW, the intended (undamaged) dark modules
    symbol_box: tuple[int, int, int, int]  # x0, y0, x1, y1 of the symbol, quiet zones excluded
    quiet_box: tuple[int, int, int, int]  # the symbol plus its quiet zones
    modules: np.ndarray = field(repr=False)  # module grid (rows x cols), True = dark

    def copy(self) -> "Label":
        return replace(self, refl=self.refl.copy(), alpha=self.alpha.copy())


def render_label(sym: Symbology, payload: str, x_px: int, rng: np.random.Generator, hrt: bool = True) -> Label:
    mods = module_matrix(sym, payload)
    if sym.linear:
        grid = np.repeat(mods, sym.height_modules, axis=0)
    else:
        grid = mods
    sym_px = np.kron(grid, np.ones((x_px, x_px), dtype=bool))
    sh, sw = sym_px.shape

    ql, qr, qt, qb = (q * x_px for q in sym.quiet)
    # label margin beyond the quiet zone, in modules
    margin = int(rng.integers(2, 6)) * x_px
    text_h = 12 * x_px if (hrt and sym.linear) else 0

    h = qt + sh + qb + text_h + 2 * margin
    w = ql + sw + qr + 2 * margin
    x0, y0 = margin + ql, margin + qt
    dark = np.zeros((h, w), dtype=bool)
    dark[y0 : y0 + sh, x0 : x0 + sw] = sym_px

    refl = np.where(dark, INK, PAPER).astype(np.float32)
    if text_h:
        # human readable text under the bars; drawn into reflectance, not into `dark`,
        # so grading and annotation only ever see the symbol
        txt = np.full((text_h, sw), 255, np.uint8)
        scale = 0.03 * x_px * 12 / max(len(payload) / 10, 1)
        (tw, th), _ = cv2.getTextSize(payload, cv2.FONT_HERSHEY_SIMPLEX, scale, max(1, x_px // 2))
        cv2.putText(
            txt,
            payload,
            (max(0, (sw - tw) // 2), (text_h + th) // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            0,
            max(1, x_px // 2),
            cv2.LINE_AA,
        )
        refl[y0 + sh + qb : y0 + sh + qb + text_h, x0 : x0 + sw] = INK + (PAPER - INK) * (txt / 255.0)

    return Label(
        sym=sym,
        payload=payload,
        x_px=x_px,
        refl=refl,
        alpha=np.ones((h, w), np.float32),
        dark=dark,
        symbol_box=(x0, y0, x0 + sw, y0 + sh),
        quiet_box=(x0 - ql, y0 - qt, x0 + sw + qr, y0 + sh + qb),
        modules=mods,
    )


def to_uint8(refl: np.ndarray) -> np.ndarray:
    return np.clip(refl * 255.0 + 0.5, 0, 255).astype(np.uint8)
