import numpy as np
import pytest
import zxingcpp

from barcodestress import grading, symbology
from barcodestress.label import render_label


def test_gs1_check_digit_known_values():
    # GS1 examples
    assert symbology.gs1_check_digit("629104150021") == "3"
    assert symbology.gs1_check_digit("400638133393") == "1"


@pytest.mark.parametrize("name", sorted(symbology.SYMBOLOGIES))
def test_every_symbology_renders_reads_and_grades_a(name, rng):
    sym = symbology.get(name)
    for _ in range(5):
        payload = symbology.make_payload(sym, rng)
        label = render_label(sym, payload, 4, rng)
        img = (label.refl * 255).astype(np.uint8)
        assert any(r.text == payload for r in zxingcpp.read_barcodes(img)), payload
        assert grading.grade(label).grade == "A"


def test_ean13_payloads_have_valid_check_digit(rng):
    sym = symbology.get("ean13")
    for _ in range(50):
        p = symbology.make_payload(sym, rng)
        assert len(p) == 13 and symbology.gs1_check_digit(p[:12]) == p[12]


@pytest.mark.parametrize("name", sorted(symbology.SYMBOLOGIES))
def test_quiet_zones_are_blank_and_sized_per_spec(name, rng):
    sym = symbology.get(name)
    x = 5
    label = render_label(sym, symbology.make_payload(sym, rng), x, rng)
    sx0, sy0, sx1, sy1 = label.symbol_box
    qx0, qy0, qx1, qy1 = label.quiet_box
    assert (sx0 - qx0, qx1 - sx1) == (sym.quiet[0] * x, sym.quiet[1] * x)
    assert not label.dark[qy0:qy1, qx0:sx0].any()
    assert not label.dark[qy0:qy1, sx1:qx1].any()
    # the symbol itself starts and ends with a dark module on its left/right edge
    assert label.dark[sy0:sy1, sx0].any() and label.dark[sy0:sy1, sx1 - 1].any()


def test_ean13_quiet_zone_is_gs1():
    assert symbology.get("ean13").quiet[:2] == (11, 7)
    assert symbology.get("code128").quiet[:2] == (10, 10)
    assert symbology.get("qr").quiet == (4, 4, 4, 4)
