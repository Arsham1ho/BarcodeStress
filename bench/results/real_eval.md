# Real-photo test: runs/final/best.pt

mAP50 0.952, mAP50-95 0.776 on 150 photos.

| condition | photos | recall@0.5 | read: full frame | read: detector crop | read: either |
|---|---|---|---|---|---|
| angle | 16 | 94% | 50% | 69% | 75% |
| blur | 37 | 82% | 24% | 27% | 30% |
| clean | 45 | 91% | 87% | 76% | 87% |
| glare | 25 | 100% | 72% | 76% | 76% |
| low_light | 27 | 81% | 70% | 59% | 70% |

Photos with known digits: 43; read correctly 34, misread 2.
