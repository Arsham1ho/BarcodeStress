# Sim-to-real benchmark

Question: does a detector trained only on BarcodeStress images find barcodes in
real phone photos, and under which conditions does it stop?

## 1. Train on synthetic data

```
uv run barcodestress generate templates/retail-stress.yaml --out data/train-3k --count 3000 --seed 101
uv run barcodestress validate data/train-3k
uv run --extra bench python bench/train.py data/train-3k --epochs 30 --imgsz 512 \
  --exclude symbol_washed_out --out runs/synth
```

This is the run behind the published numbers: 2,550 training and 284 validation
images after the 166 washed-out symbols are left out, 30 epochs of YOLOv8n at
512 px, 9.7 hours on a 6-core Intel laptop CPU. A T4 GPU (Colab or Kaggle free
tier) does it in well under an hour.

Intel Macs: current PyTorch has no Intel macOS wheels. The bench scripts only
need ultralytics, OpenCV and zxing-cpp, not this package, so run them in their
own environment with the last Intel build:

```
uv run --no-project --python 3.11 --with torch==2.2.2 --with torchvision==0.17.2 \
  --with 'numpy<2' --with 'opencv-python-headless<4.11' --with 'ultralytics<8.4' \
  --with 'zxing-cpp<3' --with pyyaml python bench/train.py ...
```

## 2. The real test set: 150 camera-phone photos

`bench/real/artelab-150/` holds 150 real photos of product EAN-13 barcodes from
the ArTe-Lab 1D barcode collection (University of Insubria, CC BY 3.0, citations
in its `SOURCES.md`), with boxes from the dataset's pixel-exact masks.
Rebuild it from the source archives with:

```
uv run python bench/prepare_artelab.py --out bench/real/artelab-150
```

Each photo is tagged with a condition measured from its pixels: glare (clipped
pixels on the barcode), low light (mean brightness), blur (Laplacian variance),
angle (mask fill of its rotated rectangle) or clean. The set keeps every hard
photo (25 glare, 27 low light, 37 blur, 16 angle) and 45 clean ones.

To test on your own photos instead, `barcodestress autolabel ~/Pictures/barcodes --out real/mine`
proposes boxes by decoding them; review them in any YOLO labelling tool and fill in
`conditions.csv`.

## 3. Test

```
uv run --extra bench python bench/eval_real.py runs/synth/train/weights/best.pt bench/real/artelab-150
```

Writes `real_eval.md`: mAP50 and mAP50-95, and per condition the detection recall
and the decode rate on the full frame, on the detector's crops, and either.

Published result ([results/real_eval.md](results/real_eval.md)): mAP50
0.952, mAP50-95 0.776; 34 of 43 photos with known digits read
correctly, 2 misread.

For the synthetic+real comparison, split the real photos (for example 50 train,
100 test) and train again with `--extra real/train`.
