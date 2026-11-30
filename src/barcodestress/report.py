"""Quality report from validation.json: Markdown, HTML, a chart and sample grids."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import cv2
import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .scene import CONDITIONS  # noqa: E402

INK = "#1d1d1f"
MUTED = "#8a8a8e"
ACCENT = "#d9480f"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a read rate."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _rate_rows(rows: list[dict], key) -> list[dict]:
    groups: dict = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r["read"])
    out = []
    for k in sorted(groups, key=lambda v: (str(v[0]) if isinstance(v, tuple) else str(v), v)):
        v = groups[k]
        lo, hi = wilson(sum(v), len(v))
        out.append({"key": k, "n": len(v), "read": sum(v), "rate": sum(v) / len(v), "lo": lo, "hi": hi})
    return out


def _md_table(rows: list[dict], label: list[str]) -> str:
    head = "| " + " | ".join(label) + " | images | read | read rate | 95% CI |\n|" + "---|" * (len(label) + 4)
    lines = []
    for r in rows:
        k = r["key"] if isinstance(r["key"], tuple) else (r["key"],)
        lines.append(
            "| " + " | ".join(str(x) for x in k) + f" | {r['n']} | {r['read']} | {r['rate']:.0%} | {r['lo']:.0%} to {r['hi']:.0%} |"
        )
    return head + "\n" + "\n".join(lines)


THEMES = {
    # categorical slots 1-4 of the validated reference palette, per surface
    "light": {"bg": "#ffffff", "ink": "#191919", "muted": "#666666", "grid": "#e8e8ea",
              "series": {"motion_blur": "#257de0", "perspective": "#f47230", "glare": "#00b894", "low_light": "#f2a600"},
              "bar": "#257de0"},
    "dark": {"bg": "#0d1117", "ink": "#e6edf3", "muted": "#9198a1", "grid": "#262c36",
             "series": {"motion_blur": "#338ced", "perspective": "#e76624", "glare": "#00a888", "low_light": "#d28e05"},
             "bar": "#338ced"},
}


def _chart(by_cell: list[dict], by_grade: list[dict], out: Path, theme: str = "light", transparent: bool = False) -> None:
    t = THEMES[theme]
    pct = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"width_ratios": [3, 2]}, facecolor=t["bg"])
    ax = axes[0]
    clean = next((r for r in by_cell if r["key"][0] == "clean"), None)
    ends: list[list] = []
    for cond in ("motion_blur", "perspective", "glare", "low_light"):
        pts = [r for r in by_cell if r["key"][0] == cond]
        if not pts:
            continue
        xs = ([0] if clean else []) + [r["key"][1] for r in pts]
        ys = ([clean["rate"]] if clean else []) + [r["rate"] for r in pts]
        c = t["series"][cond]
        ax.plot(xs, ys, color=c, lw=2.2, marker="o", ms=5.5, mec=t["bg"], mew=1.5, label=cond.replace("_", " "), zorder=3)
        ends.append([ys[-1], xs[-1], cond.replace("_", " ")])
    if clean:
        ax.plot([0], [clean["rate"]], "o", color=t["ink"], ms=6, mec=t["bg"], mew=1.5, zorder=4)
    # direct labels at the line ends, pushed apart so they never overlap
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 0.075)
    for y, x, name in ends:
        ax.annotate(name, (x, y), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9, color=t["ink"])
    ax.set_xticks([0, 1, 2, 3], ["clean", "1", "2", "3"])
    ax.set_xlabel("severity", color=t["muted"])
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlim(-0.2, 3.85)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, 1.13), ncol=4, frameon=False, fontsize=9, labelcolor=t["ink"],
              handlelength=1.2, columnspacing=1.4)
    ax.set_title("Read rate by capture condition", loc="left", fontsize=11, color=t["ink"], pad=26, fontweight="semibold")

    ax = axes[1]
    xs = np.arange(len(by_grade))
    ax.bar(xs, [r["rate"] for r in by_grade], color=t["bar"], width=0.58, zorder=2)
    ax.errorbar(xs, [r["rate"] for r in by_grade],
                yerr=[[r["rate"] - r["lo"] for r in by_grade], [r["hi"] - r["rate"] for r in by_grade]],
                fmt="none", ecolor=t["ink"], elinewidth=1.1, capsize=3.5, zorder=3)
    ax.set_xticks(xs, [f"{r['key']}\nn={r['n']}" for r in by_grade])
    ax.set_xlabel("ISO print grade, measured", color=t["muted"])
    ax.set_ylim(0, 1.03)
    ax.set_title("Read rate by print grade", loc="left", fontsize=11, color=t["ink"], pad=26, fontweight="semibold")
    for a in axes:
        a.set_facecolor(t["bg"])
        a.yaxis.set_major_formatter(pct)
        a.spines[["top", "right", "left"]].set_visible(False)
        a.spines["bottom"].set_color(t["grid"])
        a.tick_params(colors=t["muted"], labelsize=9, length=0)
        a.grid(axis="y", color=t["grid"], lw=0.8)
        a.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out, dpi=160, transparent=transparent, facecolor="none" if transparent else t["bg"])
    plt.close(fig)


def _grid(root: Path, rows: list[dict], out: Path, n: int = 8, tile: int = 240) -> None:
    tiles = []
    for r in rows[:n]:
        img = cv2.imread(str(root / r["file"]))
        img = cv2.resize(img, (tile, int(tile * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
        colour = (60, 160, 40) if r["read"] else (40, 40, 200)
        img = cv2.copyMakeBorder(img, 4, 22, 4, 4, cv2.BORDER_CONSTANT, value=colour)
        text = f"{r['symbology']} {r['print_grade']} s{r['severity']} {r['module_px']:.1f}px"
        cv2.putText(img, text, (6, img.shape[0] - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(img)
    if not tiles:
        return
    while len(tiles) % 4:
        tiles.append(np.full_like(tiles[0], 255))
    grid = np.vstack([np.hstack(tiles[i : i + 4]) for i in range(0, len(tiles), 4)])
    cv2.imwrite(str(out), grid, [cv2.IMWRITE_JPEG_QUALITY, 85])


def build(root: str | Path) -> Path:
    root = Path(root)
    v = json.loads((root / "validation.json").read_text())
    rows = v["rows"]
    rep = root / "report"
    rep.mkdir(exist_ok=True)

    by_cell = _rate_rows(rows, lambda r: (r["condition"], r["severity"]))
    by_grade = _rate_rows(rows, lambda r: r["print_grade"])
    by_sym = _rate_rows(rows, lambda r: r["symbology"])
    by_sym_cond = _rate_rows(rows, lambda r: (r["symbology"], r["condition"]))
    by_grade_easy = _rate_rows([r for r in rows if r["severity"] <= 1], lambda r: r["print_grade"])
    status = defaultdict(int)
    for r in rows:
        status[r["status"]] += 1
    problems = defaultdict(list)
    for r in rows:
        for p in r["problems"]:
            problems[p].append(r["file"])

    _chart(by_cell, by_grade, rep / "read_rate.png")
    for cond in CONDITIONS:
        sel = sorted([r for r in rows if r["condition"] == cond], key=lambda r: (r["severity"], r["image_id"]))
        # spread the grid across severities
        picked = []
        for s in sorted({r["severity"] for r in sel}):
            picked += [r for r in sel if r["severity"] == s][: 8 // max(1, len({r["severity"] for r in sel}))]
        _grid(root, picked, rep / f"grid_{cond}.jpg")
    suspects = [r for r in rows if r["status"] in ("suspect", "generator_bug") or r["problems"]]
    _grid(root, suspects, rep / "grid_suspects.jpg", n=12)
    with open(rep / "suspects.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "status", "problems", "symbology", "condition", "severity", "print_grade", "module_px", "decoded"])
        for r in suspects:
            w.writerow([r["file"], r["status"], ";".join(r["problems"]), r["symbology"], r["condition"], r["severity"],
                        r["print_grade"], r["module_px"], ";".join(d["text"] for d in r["decoded"])])

    n = len(rows)
    read = sum(r["read"] for r in rows)
    checks = [
        ("Generator bugs (flat label not grade A before damage)", status.get("generator_bug", 0)),
        ("Misreads (a different valid code of the same symbology)", len(problems.get("misread", []))),
        ("Another symbology decoded", len(problems.get("other_code", []))),
        ("Box drift (decoded position off the annotation)", len(problems.get("box_drift", []))),
        ("Annotations outside the frame or degenerate", len(problems.get("box_outside_image", [])) + len(problems.get("degenerate_box", []))),
        ("COCO / YOLO disagreements", len(v["yolo_coco_mismatches"])),
        ("Symbol washed out (annotated, >= 90% of its box clipped)", len(problems.get("symbol_washed_out", []))),
        ("Exact duplicate images", len(v["exact_duplicates"])),
        ("Near duplicates (symbol dHash distance <= 6 of 256 bits)", len(v["near_duplicates"])),
        ("Symbologies off their template weight (|z| >= 3)", sum(not b["ok"] for b in v["class_balance"])),
    ]
    md = f"""# Quality report: {root.name}

{n} images. zxing-cpp read {read} ({read / n:.0%}).

| status | images |
|---|---|
""" + "\n".join(f"| {k} | {status.get(k, 0)} |" for k in ("read", "by_design", "suspect", "generator_bug")) + """

`suspect`: not read although print grade is A to C, the condition is clean or
severity 1, and modules are at least 2 px. `by_design`: not read, with a grade or
condition expected to stop a reader.

## Checks

| check | count |
|---|---|
""" + "\n".join(f"| {k} | {c} |" for k, c in checks) + f"""

![read rate](read_rate.png)

## By condition and severity

{_md_table(by_cell, ["condition", "severity"])}

## By print grade (ISO/IEC 15416, measured on the flat label)

{_md_table(by_grade, ["grade"])}

Only clean and severity 1 captures, so the print grade is the main obstacle:

{_md_table(by_grade_easy, ["grade"])}

## By symbology

{_md_table(by_sym, ["symbology"])}

{_md_table(by_sym_cond, ["symbology", "condition"])}

## Samples

Green border: read. Red: not read. Caption: symbology, print grade, severity, module size in pixels.

""" + "\n".join(f"### {c.replace('_', ' ')}\n\n![{c}](grid_{c}.jpg)\n" for c in CONDITIONS if (rep / f"grid_{c}.jpg").exists())
    if suspects:
        md += "\n### Suspects and problems\n\n![suspects](grid_suspects.jpg)\n\nFull list: `suspects.csv`.\n"
    (rep / "report.md").write_text(md)
    (rep / "index.html").write_text(_html(md, root.name))
    return rep


def page(body_md: str, title: str, nav: str = "", backdrop: str | None = None) -> str:
    from . import web

    return web.shell(title, web.md_to_html(body_md), backdrop=backdrop, nav_html=nav)


def _html(md: str, title: str) -> str:
    return page(md, f"{title} quality report", backdrop="grid_clean.jpg")
