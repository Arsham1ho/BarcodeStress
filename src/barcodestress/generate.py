"""Build a dataset from a template: images, COCO, YOLO, manifest and card."""

from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import yaml

from . import __version__, damage, grading, scene, symbology
from .label import render_label
from .template import Template, from_dict

LETTERS = grading.LETTERS


def _pick(rng: np.random.Generator, weights: dict[str, float]) -> str:
    keys = list(weights)
    p = np.array([float(weights[k]) for k in keys])
    return keys[int(rng.choice(len(keys), p=p / p.sum()))]


def image_rng(seed: int, index: int) -> np.random.Generator:
    """Each image has its own stream, so any image can be rebuilt on its own and
    the result does not depend on worker count or order."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), int(index)]))


def render_one(tpl: Template, index: int, bg_paths: list[Path] | None = None) -> tuple[bytes, dict]:
    rng = image_rng(tpl["seed"], index)
    W, H = tpl["image_size"]
    condition, severity = tpl.cells[index % len(tpl.cells)]
    sym = symbology.get(_pick(rng, tpl["symbologies"]))
    payload = symbology.make_payload(sym, rng)
    lo, hi = tpl["label"]["x_px"]
    x_px = int(rng.integers(lo, hi + 1))
    label = render_label(sym, payload, x_px, rng, hrt=tpl["label"]["human_readable"])

    clean_grade = grading.grade(label)
    target = _pick(rng, tpl["print_grades"])
    dmg = damage.damage_to_grade(label, target, rng)
    label = dmg.label

    if condition == "perspective":
        tilt = scene.TILT_DEG[severity - 1]
    else:
        tilt = float(rng.uniform(0, scene.BASE_TILT_DEG))
    mlo, mhi = tpl["module_px"]
    pose = None
    module_px = float(rng.uniform(mlo, mhi))
    for _ in range(12):
        pose = scene.place(label, rng, (W, H), module_px, float(tilt), float(tpl["roll_deg"]))
        if pose is not None:
            break
        module_px = max(mlo * 0.5, module_px * 0.85)  # label does not fit: shrink it
    if pose is None:
        raise RuntimeError(f"image {index}: label does not fit in {W}x{H}; lower module_px")

    _, procedural_share = tpl.background_spec
    if bg_paths and rng.random() >= procedural_share:
        bg, bg_name = scene.photo_background(rng, H, W, bg_paths)
    else:
        bg, bg_name = scene.procedural_background(rng, H, W)
    img = scene.composite(bg, label, pose, rng)
    poly = scene.project(scene.symbol_polygon(label), pose.homography)

    params: dict = {}
    if condition == "low_light":
        img, params = scene.low_light(img, severity, rng)
    elif condition == "glare":
        img, params = scene.glare(img, severity, rng, poly)
    elif condition == "motion_blur":
        img, params = scene.motion_blur(img, severity, rng, pose)
    data, _, quality = scene.finish(img, rng, iso_noise=condition == "low_light")

    x0, y0 = np.clip(poly.min(0), 0, [W, H])
    x1, y1 = np.clip(poly.max(0), 0, [W, H])
    record = {
        "index": index,
        "file": f"images/{index:06d}.jpg",
        "width": W,
        "height": H,
        "symbology": sym.name,
        "payload": payload,
        "condition": condition,
        "severity": severity,
        "condition_params": params,
        "print_grade_target": target,
        "print_grade": dmg.measured.grade,
        "print_grade_value": round(dmg.measured.value, 3),
        "print_grade_params": {k: round(v, 4) for k, v in dmg.measured.params.items()},
        "damage_kinds": list(dmg.kinds) if dmg.severity > 0 else [],
        "damage_severity": round(dmg.severity, 3),
        "clean_label_grade": clean_grade.grade,
        "label_x_px": x_px,
        "module_px": round(pose.module_px, 3),
        "roll_deg": round(pose.roll_deg, 2),
        "tilt_deg": round(pose.tilt_deg, 2),
        "tilt_axis_deg": round(pose.tilt_axis_deg, 1),
        "background": bg_name,
        "jpeg_quality": quality,
        "polygon": [round(float(v), 2) for v in poly.ravel()],
        "bbox": [round(float(x0), 2), round(float(y0), 2), round(float(x1 - x0), 2), round(float(y1 - y0), 2)],
    }
    return data, record


def _worker(args):
    raw, path, out, indices = args
    tpl = from_dict(raw, path=Path(path) if path else None)
    bg = tpl.background_paths()
    out = Path(out)
    records = []
    for i in indices:
        data, rec = render_one(tpl, i, bg)
        (out / rec["file"]).write_bytes(data)
        records.append(rec)
    return records


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def polygon_area(poly: list[float]) -> float:
    p = np.array(poly).reshape(-1, 2)
    return float(abs(cv2.contourArea(p.astype(np.float32))))


def write_coco(tpl: Template, records: list[dict], out: Path) -> None:
    cats = list(tpl["symbologies"])
    coco = {
        "info": {
            "description": f"BarcodeStress {tpl.name} v{tpl.version}",
            "version": f"{tpl.version}",
            "seed": tpl["seed"],
            "template_sha256": tpl.sha256,
            "generator": f"barcodestress {__version__}",
        },
        "categories": [{"id": i + 1, "name": c, "supercategory": "barcode"} for i, c in enumerate(cats)],
        "images": [],
        "annotations": [],
    }
    for r in records:
        img_id = r["index"] + 1
        attrs = {k: v for k, v in r.items() if k not in ("file", "width", "height", "polygon", "bbox", "index")}
        coco["images"].append(
            {"id": img_id, "file_name": r["file"], "width": r["width"], "height": r["height"], "attributes": attrs}
        )
        coco["annotations"].append(
            {
                "id": img_id,
                "image_id": img_id,
                "category_id": cats.index(r["symbology"]) + 1,
                "bbox": r["bbox"],
                "segmentation": [r["polygon"]],
                "area": round(polygon_area(r["polygon"]), 2),
                "iscrowd": 0,
                "attributes": {"payload": r["payload"]},
            }
        )
    (out / "annotations").mkdir(exist_ok=True)
    (out / "annotations" / "coco.json").write_text(json.dumps(coco, indent=1))


def write_yolo(tpl: Template, records: list[dict], out: Path) -> None:
    cats = list(tpl["symbologies"])
    (out / "labels").mkdir(exist_ok=True)
    for r in records:
        x, y, w, h = r["bbox"]
        W, H = r["width"], r["height"]
        line = f"{cats.index(r['symbology'])} {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}\n"
        (out / "labels" / f"{r['index']:06d}.txt").write_text(line)
    # no absolute `path`: ultralytics resolves train/val next to this file, and the
    # dataset stays movable without carrying the machine's folder names
    (out / "data.yaml").write_text(
        yaml.safe_dump({"train": "images", "val": "images", "names": dict(enumerate(cats))})
    )


def write_manifest(out: Path) -> dict:
    files = sorted(
        [p for p in (out / "images").iterdir()]
        + [p for p in (out / "labels").iterdir()]
        + [out / "annotations" / "coco.json"]
    )
    manifest = {str(p.relative_to(out)): _sha(p) for p in files}
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    (out / "manifest.json").write_text(json.dumps({"sha256": digest, "files": manifest}, indent=1))
    return {"sha256": digest, "files": manifest}


def generate(tpl: Template, out: str | Path, workers: int | None = None, progress=None) -> list[dict]:
    out = Path(out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    count = int(tpl["count"])
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    chunks = [list(range(i, count, workers * 4)) for i in range(min(count, workers * 4))]
    path = str(tpl.path) if tpl.path else None
    records: list[dict] = []
    if workers == 1:
        for c in chunks:
            records += _worker((tpl.raw, path, str(out), c))
            if progress:
                progress(len(records), count)
    else:
        with ProcessPoolExecutor(workers) as ex:
            for recs in ex.map(_worker, [(tpl.raw, path, str(out), c) for c in chunks]):
                records += recs
                if progress:
                    progress(len(records), count)
    records.sort(key=lambda r: r["index"])
    (out / "template.yaml").write_text(yaml.safe_dump(tpl.raw, sort_keys=False))
    write_coco(tpl, records, out)
    write_yolo(tpl, records, out)
    manifest = write_manifest(out)
    from .card import write_card

    write_card(tpl, records, manifest, out)
    return records
