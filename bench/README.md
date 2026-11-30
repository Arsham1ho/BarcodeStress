# Sim-to-real benchmark

Question: does a detector trained only on BarcodeStress images find barcodes in
real phone photos, and under which conditions does it stop?

## 1. Train on synthetic data

```
uv run barcodestress generate templates/retail-stress.yaml --out data/retail-5k --count 5000
uv run --extra bench python bench/train.py data/retail-5k --epochs 40 --out runs/synth
```

5,000 images take about 20 minutes on an 8-core laptop. Training wants a GPU:
40 epochs of YOLOv8n at 640 px is roughly an hour on a T4 (Colab or Kaggle
free tier) and much longer on a laptop CPU.

Intel Macs: current PyTorch has no Intel macOS wheels. The bench scripts only
need ultralytics, OpenCV and zxing-cpp, not this package, so run them in their
own environment with the last Intel build:

```
uv run --no-project --python 3.11 --with torch==2.2.2 --with torchvision==0.17.2 \
  --with 'numpy<2' --with 'opencv-python-headless<4.11' --with 'ultralytics<8.4' \
  --with 'zxing-cpp<3' --with pyyaml python bench/train.py ...
```

## 2. The real test set: 150 phone photos

Photograph product barcodes (groceries, parcels, shelf labels), one or more
symbols per photo, with the phone's normal camera app. Aim for:

| condition | photos | how |
|---|---|---|
| clean | 40 | daylight or office light, held steady, label filling a third of the frame |
| low_light | 30 | a dim room or a cupboard, no flash |
| glare | 30 | glossy packaging or a shelf label under a ceiling light, hotspot over the code |
| motion_blur | 25 | move the phone while pressing the shutter |
| perspective | 25 | 45 to 70 degrees off the label |

Then propose labels and review them:

```
uv run barcodestress autolabel ~/Pictures/barcodes --out real/test
```

`autolabel` decodes every photo with zxing-cpp and writes YOLO boxes. 2D boxes
come from the decoder's corners; linear boxes are only the scan line, and photos
that do not decode get no box. `review.csv` lists what needs a person: open the
folder in a YOLO labelling tool (CVAT, Label Studio, or `labelImg`), fix or draw
every box, then fill in `conditions.csv` (condition and severity 1 to 3).
The photos stay out of git (`real/` is ignored).

## 3. Test

```
uv run --extra bench python bench/eval_real.py runs/synth/train/weights/best.pt real/test
```

Writes `real_eval.md`: mAP50 and mAP50-95, and per condition the detection recall
and the decode rate on the full frame, on the detector's crops, and either.

For the synthetic+real comparison, split the real photos (for example 50 train,
100 test) and train again with `--extra real/train`.
