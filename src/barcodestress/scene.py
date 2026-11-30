"""Put a label in a camera frame and apply capture conditions.

Work is in linear light (0..1) until the end, where the image is gamma encoded
and JPEG compressed like a phone camera frame.

Capture conditions and what each severity level (1..3) means:
  low_light     exposure 40% / 20% / 9% of normal, Poisson shot noise and read
                noise, then auto gain back up (so noise is amplified), ISO noise
  glare         a specular hotspot over the symbol; radius 15% / 30% / 50% of the
                symbol diagonal, peak gain 0.6 / 1.2 / 2.5 (clips to white)
  motion_blur   linear blur of 0.6 / 1.2 / 2 projected modules, within 30 degrees of
                the direction across the bars
  perspective   tilt of 25 / 45 / 60 degrees out of the image plane
  clean         none of the above; tilt up to 10 degrees
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import albumentations as A
import cv2
import numpy as np

from .grading import BACKING
from .label import Label

CONDITIONS = ("clean", "low_light", "glare", "motion_blur", "perspective")
LOW_LIGHT_EXPOSURE = (0.40, 0.20, 0.09)
GLARE_RADIUS = (0.15, 0.30, 0.50)
GLARE_GAIN = (0.6, 1.2, 2.5)
BLUR_MODULES = (0.6, 1.2, 2.0)
TILT_DEG = (25.0, 45.0, 60.0)
BASE_TILT_DEG = 10.0


# ---------------------------------------------------------------- backgrounds


def _noise(rng: np.random.Generator, h: int, w: int, cells: int) -> np.ndarray:
    g = rng.random((cells, max(2, int(cells * w / h)))).astype(np.float32)
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)


def procedural_background(rng: np.random.Generator, h: int, w: int) -> tuple[np.ndarray, str]:
    """Linear-light RGB surface a label is commonly stuck to."""
    kind = ["cardboard", "wood", "shelf", "plastic", "fabric"][int(rng.integers(5))]
    if kind == "cardboard":
        base = np.array([0.32, 0.22, 0.13])
        tex = 0.75 + 0.15 * _noise(rng, h, w, 6) + 0.1 * _noise(rng, h, w, 80)
        # corrugation lines
        if rng.random() < 0.5:
            tex *= 1 - 0.04 * (np.sin(np.arange(w) / (6 + 6 * rng.random()))[None, :] > 0.8)
    elif kind == "wood":
        base = np.array([0.35, 0.2, 0.1]) * (0.6 + 0.6 * rng.random())
        warp = _noise(rng, h, w, 4) * 30
        rings = np.sin((np.arange(w)[None, :] + warp) / (4 + 8 * rng.random()))
        tex = 0.8 + 0.12 * rings + 0.08 * _noise(rng, h, w, 120)
    elif kind == "shelf":
        base = rng.choice([[0.5, 0.5, 0.52], [0.08, 0.1, 0.18], [0.6, 0.55, 0.45], [0.05, 0.05, 0.05]])
        tex = 0.92 + 0.08 * _noise(rng, h, w, 3)
        edge = int(h * (0.2 + 0.6 * rng.random()))
        tex[edge : edge + max(2, h // 60)] *= 0.4  # shelf edge
    elif kind == "plastic":
        base = rng.random(3) * 0.6 + 0.05
        tex = 0.85 + 0.15 * _noise(rng, h, w, 2)
    else:
        base = rng.random(3) * 0.5 + 0.05
        weave = np.sin(np.arange(w) / 1.3)[None, :] * np.sin(np.arange(h) / 1.3)[:, None]
        tex = 0.85 + 0.06 * weave + 0.09 * _noise(rng, h, w, 40)
    img = tex[..., None] * np.asarray(base, np.float32)[None, None, :]
    return np.clip(img, 0, 1).astype(np.float32), kind


def photo_background(rng: np.random.Generator, h: int, w: int, paths: list[Path]) -> tuple[np.ndarray, str]:
    path = paths[int(rng.integers(len(paths)))]
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"cannot read background {path}")
    ih, iw = img.shape[:2]
    scale = max(h / ih, w / iw) * (1 + 0.5 * rng.random())
    img = cv2.resize(img, (int(np.ceil(iw * scale)), int(np.ceil(ih * scale))), interpolation=cv2.INTER_AREA)
    oy = int(rng.integers(0, img.shape[0] - h + 1))
    ox = int(rng.integers(0, img.shape[1] - w + 1))
    img = img[oy : oy + h, ox : ox + w, ::-1].astype(np.float32) / 255.0
    return np.power(img, 2.2), path.name  # sRGB -> linear


# ---------------------------------------------------------------- geometry


def _rot(ax: float, ay: float, az: float) -> np.ndarray:
    cx, sx, cy, sy, cz, sz = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay), np.cos(az), np.sin(az)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rz @ ry @ rx


@dataclass
class Pose:
    roll_deg: float
    tilt_deg: float
    tilt_axis_deg: float
    module_px: float  # projected module size at the label centre
    center: tuple[float, float]
    homography: np.ndarray


def place(label: Label, rng: np.random.Generator, size: tuple[int, int], module_px: float, tilt_deg: float,
          roll_range: float) -> Pose | None:
    h, w = label.refl.shape
    W, H = size
    f = 1.1 * max(W, H)  # focal length in pixels (~ 60 degree horizontal FOV)
    roll = np.deg2rad(rng.uniform(-roll_range, roll_range))
    axis = rng.uniform(0, 2 * np.pi)
    tilt = np.deg2rad(tilt_deg)
    ax, ay = tilt * np.cos(axis), tilt * np.sin(axis)
    R = _rot(ax, ay, roll)
    scale = module_px / label.x_px  # world units per label pixel at depth f
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], float) - [w / 2, h / 2]
    pts3 = np.c_[corners * scale, np.zeros(4)] @ R.T
    for _ in range(20):
        cx = rng.uniform(0.25, 0.75) * W
        cy = rng.uniform(0.25, 0.75) * H
        z = f + pts3[:, 2]
        if np.any(z <= f * 0.2):
            return None
        dst = np.c_[cx + f * pts3[:, 0] / z, cy + f * pts3[:, 1] / z]
        if dst[:, 0].min() >= 2 and dst[:, 1].min() >= 2 and dst[:, 0].max() <= W - 3 and dst[:, 1].max() <= H - 3:
            Hm = cv2.getPerspectiveTransform(
                np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32), dst.astype(np.float32)
            )
            return Pose(np.rad2deg(roll), tilt_deg, np.rad2deg(axis), module_px, (cx, cy), Hm)
    return None


def project(points: np.ndarray, Hm: np.ndarray) -> np.ndarray:
    return cv2.perspectiveTransform(points.reshape(-1, 1, 2).astype(np.float64), Hm).reshape(-1, 2)


def symbol_polygon(label: Label) -> np.ndarray:
    x0, y0, x1, y1 = label.symbol_box
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)


# ---------------------------------------------------------------- compositing


def composite(bg: np.ndarray, label: Label, pose: Pose, rng: np.random.Generator) -> np.ndarray:
    H, W = bg.shape[:2]
    tint = np.array([1.0, 1.0, 1.0]) - rng.random(3) * np.array([0.0, 0.03, 0.08])  # warm paper
    refl = label.refl * label.alpha + BACKING * (1 - label.alpha)
    lab_rgb = refl[..., None] * tint[None, None, :]
    warped = cv2.warpPerspective(lab_rgb.astype(np.float32), pose.homography, (W, H), flags=cv2.INTER_AREA)
    alpha = cv2.warpPerspective(label.alpha, pose.homography, (W, H), flags=cv2.INTER_LINEAR)
    # soft contact shadow under the label
    shadow = cv2.GaussianBlur(alpha, (0, 0), 3 + 4 * rng.random())
    shadow = np.roll(shadow, (int(rng.integers(1, 5)), int(rng.integers(1, 5))), axis=(0, 1))
    img = bg * (1 - 0.35 * shadow[..., None])
    img = img * (1 - alpha[..., None]) + warped * alpha[..., None]
    # scene lighting: a gentle directional gradient and lens vignetting
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    ang = rng.uniform(0, 2 * np.pi)
    grad = 1 + 0.25 * (rng.random() * ((xx / W - 0.5) * np.cos(ang) + (yy / H - 0.5) * np.sin(ang)))
    vig = 1 - 0.3 * (((xx / W - 0.5) ** 2 + (yy / H - 0.5) ** 2) / 0.5)
    light = rng.uniform(0.85, 1.1)
    return (img * (grad * vig * light)[..., None]).astype(np.float32)


# ---------------------------------------------------------------- conditions


def low_light(img: np.ndarray, severity: int, rng: np.random.Generator) -> tuple[np.ndarray, dict]:
    exposure = LOW_LIGHT_EXPOSURE[severity - 1]
    full_well = 900.0  # electrons at white; a small phone sensor pixel
    signal = np.clip(img * exposure, 0, 1)
    electrons = rng.poisson(signal * full_well).astype(np.float32)
    electrons += rng.normal(0, 3.0, electrons.shape).astype(np.float32)  # read noise
    gain = rng.uniform(0.75, 1.0) / exposure  # auto exposure does not fully recover
    out = np.clip(electrons / full_well * gain, 0, 1)
    return out.astype(np.float32), {"exposure": exposure, "gain": round(float(gain), 3)}


def glare(img: np.ndarray, severity: int, rng: np.random.Generator, poly: np.ndarray) -> tuple[np.ndarray, dict]:
    H, W = img.shape[:2]
    diag = float(np.linalg.norm(poly.max(0) - poly.min(0)))
    c = poly.mean(0) + (rng.random(2) - 0.5) * (poly.max(0) - poly.min(0)) * 0.6
    r = GLARE_RADIUS[severity - 1] * diag
    gain = GLARE_GAIN[severity - 1]
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    # elongated specular lobe at a random angle
    ang = rng.uniform(0, np.pi)
    du, dv = (xx - c[0]) * np.cos(ang) + (yy - c[1]) * np.sin(ang), -(xx - c[0]) * np.sin(ang) + (yy - c[1]) * np.cos(ang)
    lobe = np.exp(-(du**2 / (2 * r**2) + dv**2 / (2 * (0.5 * r) ** 2)))
    out = img + gain * lobe[..., None] * np.array([1.0, 0.98, 0.95], np.float32)
    return out.astype(np.float32), {"center": [round(float(v), 1) for v in c], "radius": round(r, 1), "gain": gain}


def motion_blur(img: np.ndarray, severity: int, rng: np.random.Generator, pose: Pose) -> tuple[np.ndarray, dict]:
    length = BLUR_MODULES[severity - 1] * pose.module_px
    ang = np.deg2rad(pose.roll_deg + rng.uniform(-30, 30))
    k = int(np.ceil(length)) | 1
    k = max(k, 3)
    kernel = np.zeros((k, k), np.float32)
    c = (k - 1) / 2
    dx, dy = np.cos(ang) * length / 2, np.sin(ang) * length / 2
    # draw at 8x and downsample for a sub-pixel accurate line
    big = np.zeros((k * 8, k * 8), np.uint8)
    cv2.line(big, (int((c - dx) * 8 + 4), int((c - dy) * 8 + 4)), (int((c + dx) * 8 + 4), int((c + dy) * 8 + 4)), 255, 8)
    kernel = cv2.resize(big.astype(np.float32), (k, k), interpolation=cv2.INTER_AREA)
    kernel /= kernel.sum()
    out = cv2.filter2D(img, -1, kernel, borderType=cv2.BORDER_REFLECT)
    return out, {"length_px": round(float(length), 2), "angle_deg": round(float(np.rad2deg(ang)), 1)}


def finish(img: np.ndarray, rng: np.random.Generator, iso_noise: bool) -> tuple[bytes, np.ndarray, int]:
    """Gamma encode, optional sensor colour noise, JPEG encode. Returns the file bytes."""
    srgb = np.power(np.clip(img, 0, 1), 1 / 2.2)
    u8 = (srgb * 255 + 0.5).astype(np.uint8)
    if iso_noise:
        aug = A.Compose([A.ISONoise(color_shift=(0.01, 0.04), intensity=(0.2, 0.5), p=1.0)],
                        seed=int(rng.integers(2**31)))
        u8 = aug(image=u8)["image"]
    quality = int(rng.integers(80, 96))
    ok, buf = cv2.imencode(".jpg", u8[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    return buf.tobytes(), u8, quality
