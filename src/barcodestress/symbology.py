"""Symbologies, payloads and module matrices.

Every symbol is drawn from zxing-cpp's encoder at one pixel per module, so the
module grid is exact and the generator never guesses where a bar is.
Quiet zones follow the GS1 General Specifications (linear) and the ISO symbology
standards (2D), measured in modules (X).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import zxingcpp

F = zxingcpp.BarcodeFormat


@dataclass(frozen=True)
class Symbology:
    name: str
    fmt: zxingcpp.BarcodeFormat
    linear: bool
    # quiet zone in modules: left, right, top, bottom
    quiet: tuple[int, int, int, int]
    # bar height in modules (linear only)
    height_modules: int = 0


SYMBOLOGIES: dict[str, Symbology] = {
    # GS1 General Specifications 5.2.3.4: EAN-13 left quiet zone 11X, right 7X.
    # Nominal height 22.85 mm at X = 0.33 mm is ~69X.
    "ean13": Symbology("ean13", F.EAN13, True, (11, 7, 2, 2), 69),
    # GS1-128 / ISO/IEC 15417: 10X each side.
    "code128": Symbology("code128", F.Code128, True, (10, 10, 2, 2), 50),
    # ISO/IEC 18004: 4X on every side.
    "qr": Symbology("qr", F.QRCode, False, (4, 4, 4, 4)),
    # ISO/IEC 16022: 1X on every side.
    "datamatrix": Symbology("datamatrix", F.DataMatrix, False, (1, 1, 1, 1)),
}

# GS1 company prefixes from a few member organisations (Finland 64, Sweden 73,
# Germany 40-44, UK 50, Netherlands 87) so the GTINs look like retail stock.
_GS1_PREFIXES = ["64", "73", "40", "41", "50", "87"]
_CODE128_ALPHABET = list("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789-")


def gs1_check_digit(digits: str) -> str:
    """Check digit for any GS1 key (GTIN-8/12/13/14), counted from the right."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return str((10 - total % 10) % 10)


def _gtin13(rng: np.random.Generator) -> str:
    prefix = _GS1_PREFIXES[int(rng.integers(len(_GS1_PREFIXES)))]
    body = prefix + "".join(str(d) for d in rng.integers(0, 10, 12 - len(prefix)))
    return body + gs1_check_digit(body)


def make_payload(sym: Symbology, rng: np.random.Generator) -> str:
    if sym.name == "ean13":
        return _gtin13(rng)
    if sym.name == "code128":
        n = int(rng.integers(6, 15))
        return "".join(_CODE128_ALPHABET[i] for i in rng.integers(0, len(_CODE128_ALPHABET), n))
    lot = "".join(_CODE128_ALPHABET[i] for i in rng.integers(0, 26, int(rng.integers(3, 8))))
    gtin14 = "0" + _gtin13(rng)
    if sym.name == "qr":
        # GS1 Digital Link URI: GTIN (01) and batch/lot (10).
        return f"https://id.gs1.org/01/{gtin14}/10/{lot}"
    if sym.name == "datamatrix":
        return f"01{gtin14}10{lot}"
    raise ValueError(sym.name)


def module_matrix(sym: Symbology, payload: str) -> np.ndarray:
    """Boolean module grid, True = dark. Linear symbols are a single row."""
    img = np.asarray(zxingcpp.create_barcode(payload, sym.fmt).to_image(scale=1, add_quiet_zones=False))
    dark = img < 128
    if sym.linear:
        return dark[:1, :]
    return dark


def get(name: str) -> Symbology:
    try:
        return SYMBOLOGIES[name]
    except KeyError as exc:
        raise ValueError(f"unknown symbology {name!r}; known: {sorted(SYMBOLOGIES)}") from exc
