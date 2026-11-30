"""YAML dataset templates."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import grading, scene, symbology

DEFAULTS = {
    "seed": 0,
    "count": 100,
    "image_size": [960, 720],
    "backgrounds": "procedural",
    "label": {"x_px": [4, 6], "human_readable": True},
    "module_px": [1.8, 4.0],
    "roll_deg": 25,
    "print_grades": {"A": 1.0},
    "conditions": {"clean": [0]},
}


@dataclass
class Template:
    raw: dict
    path: Path | None = None

    def __getitem__(self, key):
        return self.raw[key]

    @property
    def name(self) -> str:
        return self.raw["name"]

    @property
    def version(self) -> int:
        return int(self.raw["version"])

    @property
    def cells(self) -> list[tuple[str, int]]:
        return [(c, int(s)) for c, sevs in self.raw["conditions"].items() for s in sevs]

    @property
    def sha256(self) -> str:
        """Hash of the content that decides the pixels (not seed or count)."""
        body = {k: v for k, v in self.raw.items() if k not in ("seed", "count", "description")}
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    @property
    def background_spec(self) -> tuple[str | None, float]:
        """(photo folder or None, share of images on a procedural surface)."""
        bg = self.raw["backgrounds"]
        if bg == "procedural":
            return None, 1.0
        if isinstance(bg, str):
            return bg, 0.0
        return bg["photos"], float(bg.get("procedural", 0.0))

    def background_paths(self) -> list[Path]:
        folder, _ = self.background_spec
        if folder is None:
            return []
        d = Path(folder)
        if not d.is_absolute():
            # the folder is looked for next to the template, then from the working
            # directory, then from the repository root, so a dataset's copy of the
            # template still finds `backgrounds/...` when verified from the repo
            roots = [self.path.parent if self.path else None, Path.cwd(), Path(__file__).resolve().parents[2]]
            found = [r / d for r in roots if r is not None and (r / d).is_dir()]
            if not found:
                raise ValueError(f"background folder {folder!r} not found next to the template, here, or in the repo")
            d = found[0]
        paths = sorted(p for p in d.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
        if not paths:
            raise ValueError(f"no background images in {d}")
        return paths

    def backgrounds_sha256(self) -> str | None:
        paths = self.background_paths()
        if not paths:
            return None
        h = hashlib.sha256()
        for p in paths:
            h.update(p.name.encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())
        return h.hexdigest()


def _validate(raw: dict) -> None:
    for key in ("name", "version", "symbologies"):
        if key not in raw:
            raise ValueError(f"template is missing {key!r}")
    for name, w in raw["symbologies"].items():
        symbology.get(name)
        if float(w) <= 0:
            raise ValueError(f"symbology weight for {name} must be > 0")
    for g in raw["print_grades"]:
        if g not in grading.LETTERS:
            raise ValueError(f"print grade {g!r} is not one of A B C D F")
    for c, sevs in raw["conditions"].items():
        if c not in scene.CONDITIONS:
            raise ValueError(f"unknown condition {c!r}; known: {scene.CONDITIONS}")
        for s in sevs:
            if (c == "clean") != (int(s) == 0) or not 0 <= int(s) <= 3:
                raise ValueError(f"condition {c} has severity {s}: clean takes 0, the rest 1..3")
    lo, hi = raw["module_px"]
    if not 0 < lo <= hi:
        raise ValueError("module_px must be [min, max] with 0 < min <= max")


def load(path: str | Path, **overrides) -> Template:
    path = Path(path)
    raw = yaml.safe_load(path.read_text())
    return from_dict(raw, path=path, **overrides)


def from_dict(raw: dict, path: Path | None = None, **overrides) -> Template:
    merged = json.loads(json.dumps(DEFAULTS))
    for k, v in raw.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict) and k == "label":
            merged[k].update(v)
        else:
            merged[k] = v
    for k, v in overrides.items():
        if v is not None:
            merged[k] = v
    _validate(merged)
    return Template(merged, path)
