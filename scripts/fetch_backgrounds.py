"""Download CC0 surface photos from Poly Haven for label backgrounds.

    uv run python scripts/fetch_backgrounds.py

Writes backgrounds/polyhaven/<asset>.jpg (1k diffuse maps) and SOURCES.csv.
Poly Haven assets are CC0: https://polyhaven.com/license
"""

import csv
import json
import urllib.request
from pathlib import Path

UA = {"User-Agent": "barcodestress-fetch"}
OUT = Path(__file__).resolve().parent.parent / "backgrounds" / "polyhaven"
# surfaces a label is stuck to or lies on indoors, and how many of each
WANT = [("cardboard", 4), ("paper", 3), ("plastic", 3), ("raw wood", 6), ("wood", 6), ("fabric", 6), ("leather", 2),
        ("metal", 5), ("tiles", 3), ("plaster-concrete", 4)]
SKIP = ("outdoor", "terrain", "aerial", "rock", "brick", "roofing", "road", "asphalt", "snow", "sand", "bark")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = json.loads(get("https://api.polyhaven.com/assets?t=textures"))
    chosen = {}
    for key, n in WANT:
        pool = sorted(
            a for a, v in assets.items()
            if a not in chosen
            and (key in v.get("categories", []) or key in a or key in v.get("tags", []))
            and not any(s in v.get("categories", []) for s in SKIP)
        )
        for a in pool[:n]:
            chosen[a] = key
    rows = []
    for a, key in sorted(chosen.items()):
        files = json.loads(get(f"https://api.polyhaven.com/files/{a}"))
        diff = files.get("Diffuse") or files.get("diffuse")
        if not diff:
            continue
        url = diff["1k"]["jpg"]["url"]
        (OUT / f"{a}.jpg").write_bytes(get(url))
        rows.append([f"{a}.jpg", key, assets[a]["name"], f"https://polyhaven.com/a/{a}", "CC0"])
        print(a, key)
    with open(OUT / "SOURCES.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "surface", "name", "source", "license"])
        w.writerows(rows)
    print(f"{len(rows)} backgrounds in {OUT}")


if __name__ == "__main__":
    main()
