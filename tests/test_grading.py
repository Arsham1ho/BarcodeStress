import numpy as np
import pytest

from barcodestress import damage, grading, symbology
from barcodestress.label import PAPER, render_label


def _label(name, rng, x=5):
    sym = symbology.get(name)
    return render_label(sym, symbology.make_payload(sym, rng), x, rng)


def test_letter_boundaries():
    assert [grading.letter(v) for v in (4, 3.5, 3.49, 2.5, 1.5, 0.5, 0.49)] == ["A", "A", "B", "B", "C", "D", "F"]


def test_fading_lowers_symbol_contrast_grade(rng):
    lab = _label("ean13", rng)
    # symbol contrast thresholds: A >= .70, B >= .55, C >= .40, D >= .20
    for target_sc, want in [(0.62, 3), (0.47, 2), (0.30, 1), (0.10, 0)]:
        faded = lab.copy()
        faded.refl[:] = PAPER - (PAPER - faded.refl) * (target_sc / 0.84)
        scan = grading.grade(faded).scans[0]
        assert abs(scan["sc"] - target_sc) < 0.02
        assert scan["g_sc"] == want


def _wide_bar_centres(lab, min_modules=2):
    x0, y0, x1, _ = lab.symbol_box
    row = lab.dark[y0, x0:x1].astype(np.int8)
    edges = np.flatnonzero(np.diff(np.r_[0, row, 0]))
    runs = edges.reshape(-1, 2)
    return [x0 + (a + b) // 2 for a, b in runs if b - a >= min_modules * lab.x_px]


def _void_every_wide_bar(lab, width):
    _, y0, _, y1 = lab.symbol_box
    hit = lab.copy()
    for c in _wide_bar_centres(lab):
        hit.refl[y0:y1, c - width // 2 : c - width // 2 + width] = PAPER
    return grading.grade(hit)


def test_void_size_against_the_aperture(rng):
    """X = 6 px, aperture 0.8X = 4.8 px. A void in every wide bar:
    1 px is attenuated by the aperture to Defects ~0.24 (grade C),
    2 px passes Defects 0.30 (grade F) while the symbol still decodes,
    4 px crosses the global threshold, splits the bar in two and decode fails."""
    lab = _label("code128", rng, x=6)
    one, two, four = (_void_every_wide_bar(lab, w) for w in (1, 2, 4))
    assert 0.15 < one.params["defects"] <= 0.30 and one.grade == "C"
    assert two.params["defects"] > 0.30 and two.params["decode_rate"] == 1.0 and two.grade == "F"
    assert four.params["decode_rate"] == 0.0 and four.grade == "F"


def test_ern_is_zero_for_a_flat_element():
    assert grading._ern(np.full(10, 0.8), space=True) == 0.0
    assert grading._ern(np.array([0.8, 0.8, 0.5, 0.8, 0.8]), space=True) == pytest.approx(0.3)
    assert grading._ern(np.array([0.1, 0.3, 0.1]), space=False) == pytest.approx(0.2)


@pytest.mark.parametrize("name", ["ean13", "code128", "qr", "datamatrix"])
def test_damage_hits_target_grade(name, rng):
    hits = 0
    for target in "ABCDF":
        res = damage.damage_to_grade(_label(name, rng, x=4), target, rng)
        hits += res.hit
        if res.hit:
            assert grading.grade(res.label).grade == target  # measured, not assumed
    assert hits >= 4


def test_damage_is_monotone_for_one_recipe(rng):
    lab = _label("ean13", rng)
    recipe = damage.Recipe(("fade",), damage.make_recipe(rng).u)
    values = [grading.grade(damage.apply_damage(lab, recipe, s)).value for s in np.linspace(0, 1, 6)]
    assert all(a >= b for a, b in zip(values, values[1:]))
