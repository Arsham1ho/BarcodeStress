"""Validate a generated dataset by decoding every image.

Per image:
  read            zxing-cpp decoded the annotated payload
  misread         the decoder returned a valid code of the same symbology with
                  different text (a finding about the decoder, not the data)
  other_code      something of another symbology decoded
  symbol_washed_out  90% or more of the symbol box is clipped: annotated but
                  invisible (a warning for anyone training on the data)
  box_drift       decoded, but the decoder's position is not on the annotation
  generator_bug   the flat label did not grade A before damage: the generator
                  emitted a symbol that cannot be read even when perfect
  suspect         not read although nothing about it should stop a reader:
                  print grade A-C, clean or severity 1, at least 2 px per module.
                  Worth a look by a person; may be a decoder limit or a bug.
  by_design       not read, with a print grade or condition expected to break it

Per dataset: exact and near duplicate images, class balance against the template
weights, annotations outside the frame or with no area, YOLO and COCO agreement.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import yaml
import zxingcpp

from . import symbology

FMT_TO_NAME = {s.fmt: n for n, s in symbology.SYMBOLOGIES.items()}


def _inside(pt: np.ndarray, poly: np.ndarray, grow: float = 0.1) -> bool:
    c = poly.mean(0)
    grown = c + (poly - c) * (1 + grow)
    return cv2.pointPolygonTest(grown.astype(np.float32), (float(pt[0]), float(pt[1])), False) >= 0


def _poly_iou(a: np.ndarray, b: np.ndarray) -> float:
    inter, _ = cv2.intersectConvexConvex(a.astype(np.float32), b.astype(np.float32))
    union = cv2.contourArea(a.astype(np.float32)) + cv2.contourArea(b.astype(np.float32)) - inter
    return float(inter / union) if union > 0 else 0.0


def symbol_dhash(gray: np.ndarray, bbox: list[float], n: int = 16) -> str:
    """256-bit difference hash of the annotated symbol plus a 15% margin.

    Hashing the whole frame does not work here: frames are mostly background, and
    on the retail-stress set two different images came within 11 bits while a
    re-encoded copy of one image was 16 bits away. On the symbol crop, distinct
    images were at least 11 bits apart and a re-encoded copy 8, so a duplicate
    is a distance of 6 or less.
    """
    x, y, w, h = bbox
    m = 0.15
    x0, y0 = int(max(0, x - m * w)), int(max(0, y - m * h))
    crop = gray[y0 : int(y + h * (1 + m)) + 1, x0 : int(x + w * (1 + m)) + 1]
    small = cv2.resize(crop, (n + 1, n), interpolation=cv2.INTER_AREA)
    return np.packbits((small[:, 1:] > small[:, :-1]).ravel()).tobytes().hex()


NEAR_DUPLICATE_BITS = 6
WASHED_OUT = 0.9  # clipped share of the symbol box at which nothing of it is visible


def check_image(args) -> dict:
    root, img, ann, cat_name = args
    path = Path(root) / img["file_name"]
    raw = path.read_bytes()
    bgr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    a = img["attributes"]
    out = {"image_id": img["id"], "file": img["file_name"], **{k: a[k] for k in (
        "symbology", "condition", "severity", "print_grade", "print_grade_target", "module_px", "payload")}}
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bx, by, bw, bh = (int(round(v)) for v in ann["bbox"])
    crop = gray[max(0, by) : by + bh + 1, max(0, bx) : bx + bw + 1]
    # share of the symbol's box clipped to white (glare) or crushed to black
    out["clipped"] = round(float(((crop >= 250) | (crop <= 5)).mean()) if crop.size else 1.0, 3)
    # a washed-out crop has no texture to hash: distinct images would all match
    out["dhash"] = None if out["clipped"] >= WASHED_OUT else symbol_dhash(gray, ann["bbox"])
    out["sha256"] = hashlib.sha256(raw).hexdigest()

    H, W = bgr.shape[:2]
    x, y, w, h = ann["bbox"]
    problems = []
    if w <= 1 or h <= 1:
        problems.append("degenerate_box")
    if x < 0 or y < 0 or x + w > W + 0.5 or y + h > H + 0.5:
        problems.append("box_outside_image")
    if cat_name != a["symbology"]:
        problems.append("category_mismatch")
    if ann["attributes"]["payload"] != a["payload"]:
        problems.append("payload_mismatch")

    poly = np.array(ann["segmentation"][0]).reshape(-1, 2)
    results = zxingcpp.read_barcodes(bgr)
    match = [r for r in results if r.text == a["payload"] and FMT_TO_NAME.get(r.format) == a["symbology"]]
    out["decoded"] = [{"text": r.text, "format": str(r.format)} for r in results]
    if match:
        r = match[0]
        p = r.position
        pts = np.array([[p.top_left.x, p.top_left.y], [p.top_right.x, p.top_right.y],
                        [p.bottom_right.x, p.bottom_right.y], [p.bottom_left.x, p.bottom_left.y]], float)
        out["read"] = True
        centre_ok = _inside(pts.mean(0), poly)
        iou = _poly_iou(pts, poly) if not symbology.get(a["symbology"]).linear else None
        out["position_iou"] = iou
        if not centre_ok or (iou is not None and iou < 0.5):
            problems.append("box_drift")
        out["status"] = "read"
    else:
        out["read"] = False
        same_sym = [r for r in results if FMT_TO_NAME.get(r.format) == a["symbology"]]
        if same_sym:
            # the decoder returned a valid but different code: a misread, which is a
            # finding about the decoder, not a fault in the dataset
            problems.append("misread")
        elif results:
            problems.append("other_code")
        if a["clean_label_grade"] != "A":
            out["status"] = "generator_bug"
        elif a["print_grade"] in "ABC" and a["severity"] <= 1 and a["module_px"] >= 2.0:
            out["status"] = "suspect"
        else:
            out["status"] = "by_design"
    if out["clipped"] >= WASHED_OUT:
        # still annotated, but nothing of the symbol is visible; a detector trained
        # on it learns to box a white patch. A warning, not a failure.
        problems.append("symbol_washed_out")
    if a["clean_label_grade"] != "A" and "generator_bug" not in problems:
        problems.append("generator_bug")
    out["problems"] = problems
    return out


def _yolo_agrees(root: Path, coco: dict, names: list[str]) -> list[str]:
    bad = []
    anns = {a["image_id"]: a for a in coco["annotations"]}
    for img in coco["images"]:
        lbl = root / "labels" / (Path(img["file_name"]).stem + ".txt")
        if not lbl.exists():
            bad.append(f"{lbl.name}: missing")
            continue
        cls, cx, cy, w, h = lbl.read_text().split()
        x, y, bw, bh = anns[img["id"]]["bbox"]
        W, H = img["width"], img["height"]
        ref = np.array([(x + bw / 2) / W, (y + bh / 2) / H, bw / W, bh / H])
        if names[int(cls)] != img["attributes"]["symbology"] or np.abs(ref - [float(cx), float(cy), float(w), float(h)]).max() > 1e-4:
            bad.append(f"{lbl.name}: disagrees with COCO")
    return bad


def validate(root: str | Path, workers: int | None = None) -> dict:
    root = Path(root)
    coco = json.loads((root / "annotations" / "coco.json").read_text())
    cats = {c["id"]: c["name"] for c in coco["categories"]}
    anns = {a["image_id"]: a for a in coco["annotations"]}
    jobs = [(str(root), img, anns[img["id"]], cats[anns[img["id"]]["category_id"]]) for img in coco["images"]]
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(check_image, jobs, chunksize=16))

    # duplicates
    by_sha = defaultdict(list)
    for r in rows:
        by_sha[r["sha256"]].append(r["file"])
    exact = [v for v in by_sha.values() if len(v) > 1]
    hashed = [r for r in rows if r["dhash"] is not None]
    near = []
    if hashed:
        bits = np.unpackbits(np.array([np.frombuffer(bytes.fromhex(r["dhash"]), np.uint8) for r in hashed]), axis=1)
        b = bits.astype(np.float32)
        dist = b @ (1 - b).T + (1 - b) @ b.T  # Hamming distance for every pair
        near = [(hashed[i]["file"], hashed[j]["file"], int(dist[i, j]))
                for i, j in zip(*np.nonzero(np.triu(dist <= NEAR_DUPLICATE_BITS, 1)))]

    # class balance against the template's weights
    tpl = yaml.safe_load((root / "template.yaml").read_text())
    weights = tpl["symbologies"]
    total_w = sum(weights.values())
    n = len(rows)
    balance = []
    for name, w in weights.items():
        p = w / total_w
        obs = sum(r["symbology"] == name for r in rows)
        sd = np.sqrt(n * p * (1 - p))
        z = (obs - n * p) / sd if sd > 0 else 0.0
        balance.append({"symbology": name, "expected": round(n * p, 1), "observed": obs, "z": round(float(z), 2),
                        "ok": bool(abs(z) < 3)})

    names = [coco["categories"][i]["name"] for i in range(len(coco["categories"]))]
    yolo = _yolo_agrees(root, coco, names)

    for r in rows:
        r.pop("dhash")
    result = {
        "images": n,
        "rows": rows,
        "exact_duplicates": exact,
        "near_duplicates": near,
        "class_balance": balance,
        "yolo_coco_mismatches": yolo,
    }
    (root / "validation.json").write_text(json.dumps(result, indent=1))
    return result
