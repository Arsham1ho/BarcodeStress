import numpy as np
import pytest

from barcodestress import template

SMALL = {
    "name": "test",
    "version": 1,
    "seed": 11,
    "count": 10,
    "image_size": [480, 360],
    "symbologies": {"ean13": 1, "code128": 1, "qr": 1, "datamatrix": 1},
    "module_px": [2.0, 3.0],
    "print_grades": {"A": 1, "C": 1, "F": 1},
    "conditions": {"clean": [0], "low_light": [2], "glare": [1], "motion_blur": [1], "perspective": [2]},
}


@pytest.fixture
def rng():
    return np.random.default_rng(1234)


@pytest.fixture
def small_template():
    return template.from_dict(dict(SMALL))


@pytest.fixture(scope="session")
def small_dataset(tmp_path_factory):
    from barcodestress import generate

    out = tmp_path_factory.mktemp("ds")
    generate.generate(template.from_dict(dict(SMALL)), out, workers=2)
    return out
