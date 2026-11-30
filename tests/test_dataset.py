import json

import numpy as np
import pytest

from barcodestress import generate, template, validate


def test_same_seed_same_bytes(small_template):
    a, ra = generate.render_one(small_template, 3)
    b, rb = generate.render_one(small_template, 3)
    assert a == b and ra == rb


def test_different_seed_different_image(small_template):
    other = template.from_dict({**small_template.raw, "seed": 12})
    assert generate.render_one(small_template, 3)[0] != generate.render_one(other, 3)[0]


def test_worker_count_does_not_change_output(small_template, small_dataset, tmp_path):
    generate.generate(small_template, tmp_path, workers=1)
    a = json.loads((small_dataset / "manifest.json").read_text())
    b = json.loads((tmp_path / "manifest.json").read_text())
    assert a["sha256"] == b["sha256"]


def test_conditions_are_balanced(small_dataset):
    coco = json.loads((small_dataset / "annotations" / "coco.json").read_text())
    conds = [i["attributes"]["condition"] for i in coco["images"]]
    assert {c: conds.count(c) for c in set(conds)} == {c: 2 for c in ["clean", "low_light", "glare", "motion_blur", "perspective"]}


def test_annotations_are_inside_frame_and_match_yolo(small_dataset):
    res = validate.validate(small_dataset, workers=2)
    assert res["yolo_coco_mismatches"] == []
    assert res["exact_duplicates"] == [] and res["near_duplicates"] == []
    for r in res["rows"]:
        assert not {"box_outside_image", "degenerate_box", "box_drift", "category_mismatch"} & set(r["problems"])
        assert r["status"] != "generator_bug"


def test_clean_grade_a_images_are_read(small_template, tmp_path):
    tpl = template.from_dict({**small_template.raw, "count": 8, "print_grades": {"A": 1},
                              "conditions": {"clean": [0]}, "module_px": [3.0, 3.5], "seed": 5})
    generate.generate(tpl, tmp_path, workers=2)
    res = validate.validate(tmp_path, workers=2)
    assert sum(r["read"] for r in res["rows"]) >= 7


def test_template_rejects_bad_input():
    with pytest.raises(ValueError):
        template.from_dict({"name": "x", "version": 1, "symbologies": {"pdf417": 1}})
    with pytest.raises(ValueError):
        template.from_dict({"name": "x", "version": 1, "symbologies": {"qr": 1}, "conditions": {"glare": [0]}})
    with pytest.raises(ValueError):
        template.from_dict({"name": "x", "version": 1, "symbologies": {"qr": 1}, "print_grades": {"E": 1}})


def test_wilson_interval():
    from barcodestress.report import wilson

    lo, hi = wilson(50, 100)
    assert lo == pytest.approx(0.404, abs=0.002) and hi == pytest.approx(0.596, abs=0.002)
    assert wilson(0, 0) == (0.0, 0.0)
