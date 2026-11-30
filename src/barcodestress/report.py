"""Quality report from validation.json: Markdown, HTML, a chart and sample grids."""

from __future__ import annotations

import csv
import html
import json
from collections import defaultdict
from pathlib import Path

import cv2
import matplotlib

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


def _chart(by_cell: list[dict], by_grade: list[dict], out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [3, 2]})
    ax = axes[0]
    clean = next((r for r in by_cell if r["key"][0] == "clean"), None)
    ends: list[list] = []
    for cond in CONDITIONS[1:]:
        pts = [r for r in by_cell if r["key"][0] == cond]
        if not pts:
            continue
        xs = [0] + [r["key"][1] for r in pts] if clean else [r["key"][1] for r in pts]
        ys = ([clean["rate"]] if clean else []) + [r["rate"] for r in pts]
        ax.plot(xs, ys, marker="o", lw=1.8, ms=4)
        ends.append([ys[-1], xs[-1], cond.replace("_", " ")])
    # direct labels at the line ends, pushed apart so they never overlap
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 0.07)
    for y, x, name in ends:
        ax.annotate(name, (x, y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=8, color=INK)
    ax.set_xticks([0, 1, 2, 3])
    ax.set_xlabel("severity (0 = clean)")
    ax.set_ylabel("read rate")
    ax.set_ylim(-0.02, 1.02)
    ax.set_xlim(-0.2, 3.9)
    ax.set_title("Read rate by capture condition", loc="left", fontsize=10)

    ax = axes[1]
    xs = np.arange(len(by_grade))
    ax.bar(xs, [r["rate"] for r in by_grade], color=MUTED, width=0.6)
    ax.errorbar(xs, [r["rate"] for r in by_grade],
                yerr=[[r["rate"] - r["lo"] for r in by_grade], [r["hi"] - r["rate"] for r in by_grade]],
                fmt="none", ecolor=INK, elinewidth=1, capsize=3)
    ax.set_xticks(xs, [r["key"] for r in by_grade])
    ax.set_xlabel("ISO print grade (measured)")
    ax.set_ylim(0, 1.02)
    ax.set_title("Read rate by print grade", loc="left", fontsize=10)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", color="#e5e5ea", lw=0.8)
        a.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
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


STYLE = """
:root{--ink:#16181d;--muted:#5d6470;--line:#e3e5e9;--accent:#c2410c;--bg:#fbfbfa}
*{box-sizing:border-box}
body{font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif;color:var(--ink);background:var(--bg);
max-width:1000px;margin:0 auto;padding:48px 24px 80px}
h1{font-size:34px;line-height:1.15;margin:0 0 12px;letter-spacing:-.01em}h2{font-size:21px;margin:44px 0 10px}
h3{font-size:16px;margin:26px 0 8px}p,li{max-width:70ch}a{color:var(--accent)}
table{border-collapse:collapse;margin:10px 0 18px;font-variant-numeric:tabular-nums;font-size:15px}
th,td{text-align:left;padding:5px 18px 5px 0;border-bottom:1px solid var(--line)}th{font-weight:600}
img{max-width:100%;display:block;margin:10px 0;border-radius:4px}
code{font:13.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:#f0f1f3;padding:1px 5px;border-radius:3px}
pre{background:#16181d;color:#e8e9ec;padding:14px 16px;border-radius:6px;overflow-x:auto}pre code{background:none;color:inherit;padding:0}
nav{font-size:14px;color:var(--muted);margin-bottom:28px}nav a{color:var(--muted);margin-right:16px}
"""


def _inline(text: str) -> str:
    import re

    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def md_to_html(md: str) -> str:
    """Markdown to HTML for the subset the report, card and site use: headings,
    paragraphs, tables, images, fenced code, bullet lists, bold, code, links."""
    out: list[str] = []
    table: list[str] = []
    para: list[str] = []
    items: list[str] = []
    code: list[str] | None = None

    def cells(r: str) -> list[str]:
        return [c.strip() for c in r.strip().strip("|").split("|")]

    def flush():
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()
        if table:
            rows = [r for r in table if not set(r.replace("|", "").strip()) <= set("-: ")]
            head, *body = rows
            out.append("<table><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in cells(head)) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in cells(r)) + "</tr>" for r in body)
                       + "</tbody></table>")
            table.clear()

    for line in md.splitlines():
        if code is not None:
            if line.startswith("```"):
                out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("```"):
            flush()
            code = []
        elif line.startswith("|"):
            if para or items:
                flush()
            table.append(line)
        elif line.startswith("- "):
            if para or table:
                flush()
            items.append(line[2:])
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
        elif line.startswith("#"):
            flush()
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{_inline(line[level:].strip())}</h{level}>")
        elif line.startswith("!["):
            flush()
            alt = line[2 : line.index("]")]
            src = line[line.index("(") + 1 : line.rindex(")")]
            out.append(f'<img src="{html.escape(src)}" alt="{html.escape(alt)}">')
        elif not line.strip():
            flush()
        else:
            if table or items:
                flush()
            para.append(line.strip())
    flush()
    return "".join(out)


def page(body_md: str, title: str, nav: str = "") -> str:
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{STYLE}</style></head><body>{nav}{md_to_html(body_md)}</body></html>")


def _html(md: str, title: str) -> str:
    return page(md, f"{title} quality report")
