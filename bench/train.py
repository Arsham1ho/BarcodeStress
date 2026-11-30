"""Train a YOLOv8n barcode detector on a BarcodeStress dataset.

    uv sync --extra bench
    uv run --extra bench python bench/train.py data/retail-5k --epochs 40 --out runs/synth
    uv run --extra bench python bench/train.py data/retail-5k --extra real/train --out runs/synth+real

The split is by image index (every tenth image is validation), so it is the same
on every machine. `--extra` mixes in a second YOLO folder (images/ + labels/),
for the synthetic+real comparison. Classes follow the dataset's data.yaml.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def write_split(ds: Path, extra: Path | None, work: Path) -> Path:
    images = sorted((ds / "images").glob("*.jpg"))
    train = [p for i, p in enumerate(images) if i % 10]
    val = [p for i, p in enumerate(images) if i % 10 == 0]
    if extra:
        train += sorted((extra / "images").glob("*.jpg"))
    work.mkdir(parents=True, exist_ok=True)
    (work / "train.txt").write_text("\n".join(str(p.resolve()) for p in train) + "\n")
    (work / "val.txt").write_text("\n".join(str(p.resolve()) for p in val) + "\n")
    names = yaml.safe_load((ds / "data.yaml").read_text())["names"]
    data = {"train": str((work / "train.txt").resolve()), "val": str((work / "val.txt").resolve()), "names": names}
    (work / "data.yaml").write_text(yaml.safe_dump(data))
    print(f"train {len(train)} images, val {len(val)}")
    return work / "data.yaml"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--extra", type=Path, help="extra YOLO folder to add to training (real photos)")
    ap.add_argument("--out", type=Path, default=Path("runs/synth"))
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default=None, help="cpu, mps, 0 ...")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    from ultralytics import YOLO

    data = write_split(a.dataset, a.extra, a.out)
    model = YOLO("yolov8n.pt")
    model.train(
        data=str(data),
        epochs=a.epochs,
        imgsz=a.imgsz,
        batch=a.batch,
        device=a.device,
        seed=a.seed,
        deterministic=True,
        project=str(a.out.resolve()),
        name="train",
        exist_ok=True,
        # the dataset already carries blur, glare, noise and perspective;
        # keep YOLO's own photometric augmentation light so the result measures the data
        hsv_v=0.2,
        mosaic=0.5,
        fliplr=0.0,  # mirrored barcodes do not exist
    )
    print(f"weights: {a.out / 'train' / 'weights' / 'best.pt'}")


if __name__ == "__main__":
    main()
