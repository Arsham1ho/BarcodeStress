"""Explanatory images for the site and README, made with the generator's own code.

Every frame is a real render and every "read" badge is a real zxing-cpp decode.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import zxingcpp

from barcodestress import damage, grading, scene, symbology
from barcodestress.label import render_label, to_uint8

W, H = 960, 720
BG = Path(__file__).resolve().parent.parent / "backgrounds" / "polyhaven" / "black_walnut_veneer_01.jpg"
PAYLOAD_SEED = 2026


def _save(path: Path, img: np.ndarray, q: int = 84) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".png":
        cv2.imwrite(str(path), img)
    else:
        cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, q, cv2.IMWRITE_JPEG_PROGRESSIVE, 1])


def _label():
    rng = np.random.default_rng(PAYLOAD_SEED)
    sym = symbology.get("ean13")
    return render_label(sym, symbology.make_payload(sym, rng), 5, rng)


def _background() -> np.ndarray:
    bg, _ = scene.photo_background(np.random.default_rng(3), H, W, [BG])
    return bg


def _frame(label, bg, cond: str, sev: int, module_px: float = 3.0):
    tilt = scene.TILT_DEG[sev - 1] if cond == "perspective" else 6.0
    pose = scene.place(label, np.random.default_rng(11), (W, H), module_px, tilt, 0.0)
    img = scene.composite(bg, label, pose, np.random.default_rng(5))
    poly = scene.project(scene.symbol_polygon(label), pose.homography)
    r = np.random.default_rng(7)
    if cond == "low_light":
        img, _ = scene.low_light(img, sev, r)
    elif cond == "glare":
        img, _ = scene.glare(img, sev, r, poly)
    elif cond == "motion_blur":
        img, _ = scene.motion_blur(img, sev, r, pose)
    _, rgb, _ = scene.finish(img, np.random.default_rng(9), iso_noise=cond == "low_light")
    bgr = rgb[..., ::-1].copy()
    read = any(b.text == label.payload for b in zxingcpp.read_barcodes(bgr))
    return bgr, poly, read


def _crop_to(img: np.ndarray, poly: np.ndarray, aspect=4 / 3, pad=1.9) -> np.ndarray:
    c = poly.mean(0)
    w = (poly[:, 0].max() - poly[:, 0].min()) * pad
    h = max(w / aspect, (poly[:, 1].max() - poly[:, 1].min()) * pad)
    w = h * aspect
    x0 = int(np.clip(c[0] - w / 2, 0, W - w))
    y0 = int(np.clip(c[1] - h / 2, 0, H - h))
    return img[y0 : y0 + int(h), x0 : x0 + int(w)]


def explorer(out: Path) -> dict:
    """Same label, pose and surface through every condition and severity."""
    label, bg = _label(), _background()
    clean, poly, ok = _frame(label, bg, "clean", 0)
    res = {"clean": [(0, "img/x_clean.jpg", ok)]}
    _save(out / "img/x_clean.jpg", cv2.resize(_crop_to(clean, poly), (800, 600), interpolation=cv2.INTER_AREA))
    for cond in ("low_light", "glare", "motion_blur", "perspective"):
        res[cond] = []
        for s in (1, 2, 3):
            img, p, ok = _frame(label, bg, cond, s)
            name = f"img/x_{cond}_{s}.jpg"
            # crop around the clean position so the frames line up when switching
            _save(out / name, cv2.resize(_crop_to(img, poly if cond != "perspective" else p), (800, 600), interpolation=cv2.INTER_AREA))
            res[cond].append((s, name, ok))
    return res


def pipeline(out: Path) -> list[tuple[str, str, str]]:
    """Flat symbol, damaged label, placed in the scene, captured, annotated."""
    label = _label()
    dmg = damage.damage_to_grade(label, "C", np.random.default_rng(41))
    bg = _background()

    def flat(lab):
        x0, y0, x1, y1 = lab.quiet_box
        m = 3 * lab.x_px
        refl = grading.effective_reflectance(lab)
        crop = refl[max(0, y0 - m) : y1 + 16 * lab.x_px, max(0, x0 - m) : x1 + m]
        g = to_uint8(crop)
        return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)

    steps = []
    _save(out / "img/p1.jpg", _pad43(flat(label)))
    steps.append(("img/p1.jpg", "Symbol", f"EAN-13 {label.payload}, one pixel per module, 11X and 7X quiet zones"))
    _save(out / "img/p2.jpg", _pad43(flat(dmg.label)))
    steps.append(("img/p2.jpg", "Damage", f"{', '.join(dmg.kinds)} until the grader measures grade {dmg.measured.grade}"))
    pose = scene.place(dmg.label, np.random.default_rng(11), (W, H), 3.0, 18.0, 0.0)
    img = scene.composite(bg, dmg.label, pose, np.random.default_rng(5))
    poly = scene.project(scene.symbol_polygon(dmg.label), pose.homography)
    _, rgb, _ = scene.finish(img, np.random.default_rng(9), iso_noise=False)
    placed = rgb[..., ::-1].copy()
    _save(out / "img/p3.jpg", cv2.resize(_crop_to(placed, poly, pad=1.55), (800, 600), interpolation=cv2.INTER_AREA))
    steps.append(("img/p3.jpg", "Scene", "tilted 18 degrees on a CC0 walnut photo, with shadow and uneven light"))
    g, _ = scene.glare(img, 1, np.random.default_rng(7), poly)
    _, rgb, _ = scene.finish(g, np.random.default_rng(9), iso_noise=False)
    cap = rgb[..., ::-1].copy()
    _save(out / "img/p4.jpg", cv2.resize(_crop_to(cap, poly, pad=1.55), (800, 600), interpolation=cv2.INTER_AREA))
    steps.append(("img/p4.jpg", "Capture", "glare at severity 1, gamma and JPEG like a phone frame"))
    ann = cap.copy()
    pts = poly.astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(ann, [pts], True, (61, 106, 255), 3, cv2.LINE_AA)
    x0, y0 = poly.min(0).astype(int)
    x1, y1 = poly.max(0).astype(int)
    cv2.rectangle(ann, (x0, y0), (x1, y1), (255, 255, 255), 1, cv2.LINE_AA)
    _save(out / "img/p5.jpg", cv2.resize(_crop_to(ann, poly, pad=1.55), (800, 600), interpolation=cv2.INTER_AREA))
    read = any(b.text == label.payload for b in zxingcpp.read_barcodes(cap))
    steps.append(("img/p5.jpg", "Annotate",
                  f"exact polygon and box from the same homography; zxing-cpp {'read it' if read else 'did not read it'}"))
    return steps


def _pad43(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    H2 = max(h, int(w * 3 / 4))
    W2 = int(H2 * 4 / 3)
    canvas = np.full((H2, W2, 3), (38, 34, 30), np.uint8)
    y, x = (H2 - h) // 2, (W2 - w) // 2
    canvas[y : y + h, x : x + w] = img
    return cv2.resize(canvas, (800, 600), interpolation=cv2.INTER_AREA)


def grades(out: Path) -> tuple[list[dict], dict]:
    """The same label damaged to each grade, and the scan profile of grade C."""
    label = _label()
    rows = []
    profile = {}
    for i, g in enumerate("ABCDF"):
        d = damage.damage_to_grade(label, g, np.random.default_rng(300 + i))
        x0, y0, x1, y1 = d.label.quiet_box
        refl = grading.effective_reflectance(d.label)
        crop = to_uint8(refl[y0:y1, x0:x1])
        crop = cv2.resize(crop, (crop.shape[1] // 2 * 2 // 2, crop.shape[0] // 2), interpolation=cv2.INTER_AREA)
        name = f"img/g_{g}.png"
        _save(out / name, crop)
        p = d.measured.params
        rows.append({"grade": d.measured.grade, "target": g, "img": name, "kinds": list(d.kinds),
                     "sc": p["sc"], "mod": p["mod"], "defects": p["defects"], "decode": p["decode_rate"]})
        if g == "C":
            ap = grading._aperture(refl, d.label.x_px)
            sy0, sy1 = d.label.symbol_box[1], d.label.symbol_box[3]
            row = ap[(sy0 + sy1) // 2, x0:x1]
            profile = {"r": row.tolist(), "x_px": d.label.x_px, "rmax": float(row.max()), "rmin": float(row.min())}
    return rows, profile


# ---------------------------------------------------------------- README images

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

_FONT = "/System/Library/Fonts/SFNS.ttf"


def _font(size: int, bold: bool = False):
    try:
        f = ImageFont.truetype(_FONT, size)
        if bold:
            try:
                f.set_variation_by_name("Semibold")
            except Exception:
                pass
        return f
    except OSError:
        return ImageFont.load_default()


CANVAS = (13, 17, 23)  # GitHub dark canvas; the strips read on both themes as framed images
INK = (230, 237, 243)
MUTED = (145, 152, 161)
OK = (47, 209, 124)
NO = (255, 90, 90)


def _strip(cells: list[tuple[Path, str, str, tuple | None]], out: Path, tile=(400, 300)) -> None:
    """A row of framed images with a title and a caption under each."""
    tw, th = tile
    gap, pad, cap_h = 16, 24, 70
    W2 = pad * 2 + len(cells) * tw + (len(cells) - 1) * gap
    H2 = pad * 2 + th + cap_h
    im = Image.new("RGB", (W2, H2), CANVAS)
    d = ImageDraw.Draw(im)
    for i, (src, title, cap, dot) in enumerate(cells):
        x = pad + i * (tw + gap)
        tile_img = Image.open(src).convert("RGB")
        tile_img = tile_img.resize((tw, int(tile_img.height * tw / tile_img.width)), Image.LANCZOS)
        if tile_img.height != th:
            top = max(0, (tile_img.height - th) // 2)
            canvas = Image.new("RGB", (tw, th), (32, 36, 44))
            canvas.paste(tile_img.crop((0, top, tw, top + min(th, tile_img.height))), (0, max(0, (th - tile_img.height) // 2)))
            tile_img = canvas
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), 14, fill=255)
        im.paste(tile_img, (x, pad), mask)
        ty = pad + th + 14
        tx = x
        if dot:
            d.ellipse((x, ty + 6, x + 10, ty + 16), fill=dot)
            tx = x + 18
        d.text((tx, ty), title, font=_font(20, True), fill=INK)
        d.text((x, ty + 30), cap, font=_font(15), fill=MUTED)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88, optimize=True)


def readme_images(site: Path, docs: Path, ex: dict, pipe: list, ladder: list) -> None:
    label = {"clean": "Clean", "low_light": "Low light", "glare": "Glare", "motion_blur": "Motion blur", "perspective": "Steep tilt"}
    picks = [("clean", 0), ("low_light", 3), ("glare", 2), ("glare", 3), ("motion_blur", 2), ("motion_blur", 3), ("perspective", 3)]
    cells = []
    for c, s in picks:
        _, src, ok = ex[c][0] if s == 0 else ex[c][s - 1]
        cells.append((site / src, label[c] + ("" if s == 0 else f" {s}"), "decoded" if ok else "not read", OK if ok else NO))
    _strip(cells, docs / "explorer.jpg", tile=(320, 240))
    # hero: the eight gallery frames, 4 x 2 with rounded corners
    shots = sorted(site.glob("img/shot_*.jpg"))
    tw, th, gap = 480, 360, 12
    hero = Image.new("RGB", (4 * tw + 3 * gap, 2 * th + gap), CANVAS)
    for i, f in enumerate(shots[:8]):
        t = Image.open(f).convert("RGB").resize((tw, th), Image.LANCZOS)
        m = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, tw - 1, th - 1), 16, fill=255)
        hero.paste(t, ((i % 4) * (tw + gap), (i // 4) * (th + gap)), m)
    hero.save(docs / "samples.jpg", quality=86, optimize=True)
    _strip([(site / src, f"{i + 1}  {t}", _short(c), None) for i, (src, t, c) in enumerate(pipe)], docs / "pipeline.jpg", tile=(320, 240))
    _strip([(site / r["img"], f"Grade {r['grade']}", f"SC {r['sc']:.2f}  MOD {r['mod']:.2f}  DEF {r['defects']:.2f}", None) for r in ladder],
           docs / "grades.jpg", tile=(320, 200))


def _short(c: str) -> str:
    return c if len(c) <= 34 else c[:33].rsplit(" ", 1)[0] + "..."
