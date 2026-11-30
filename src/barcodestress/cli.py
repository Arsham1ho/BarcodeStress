"""barcodestress command line."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from . import __version__


def _progress(done: int, total: int) -> None:
    print(f"\r  {done}/{total} images", end="" if done < total else "\n", file=sys.stderr, flush=True)


def cmd_generate(a) -> int:
    from . import generate, template

    tpl = template.load(a.template, seed=a.seed, count=a.count)
    out = Path(a.out)
    if out.exists() and any(out.iterdir()) and not a.force:
        print(f"{out} is not empty; pass --force to write into it", file=sys.stderr)
        return 2
    t = time.time()
    print(f"{tpl.name} v{tpl.version}: {tpl['count']} images, seed {tpl['seed']} -> {out}", file=sys.stderr)
    recs = generate.generate(tpl, out, workers=a.workers, progress=_progress)
    hit = sum(r["print_grade"] == r["print_grade_target"] for r in recs)
    print(f"done in {time.time() - t:.0f}s; print grade on target for {hit}/{len(recs)}", file=sys.stderr)
    print(json.loads((out / "manifest.json").read_text())["sha256"])
    return 0


def cmd_validate(a) -> int:
    from . import report, validate

    res = validate.validate(a.dataset, workers=a.workers)
    status = Counter(r["status"] for r in res["rows"])
    n = res["images"]
    print(f"{n} images: " + ", ".join(f"{k} {status.get(k, 0)}" for k in ("read", "by_design", "suspect", "generator_bug")))
    bugs = status.get("generator_bug", 0)
    hard = sum(1 for r in res["rows"] for p in r["problems"] if p in ("box_drift", "box_outside_image",
                                                                     "degenerate_box", "category_mismatch", "payload_mismatch"))
    hard += len(res["yolo_coco_mismatches"]) + len(res["exact_duplicates"]) + len(res["near_duplicates"])
    misreads = sum("misread" in r["problems"] for r in res["rows"])
    if misreads:
        print(f"{misreads} misreads: the decoder returned a different valid code (see report)")
    if not a.no_report:
        rep = report.build(a.dataset)
        print(f"report: {rep / 'index.html'}")
    if bugs or hard:
        print(f"FAIL: {bugs} generator bugs, {hard} annotation or duplicate problems", file=sys.stderr)
        return 1
    return 0


def cmd_report(a) -> int:
    from . import report

    print(report.build(a.dataset) / "index.html")
    return 0


def cmd_verify(a) -> int:
    from . import generate, template

    ds = Path(a.dataset)
    want = json.loads((ds / "manifest.json").read_text())
    tpl = template.load(ds / "template.yaml")
    if tpl["backgrounds"] != "procedural" and not Path(tpl["backgrounds"]).is_absolute():
        print("note: relative background folder is resolved from the dataset folder", file=sys.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        generate.generate(tpl, tmp, workers=a.workers, progress=_progress)
        got = json.loads((Path(tmp) / "manifest.json").read_text())
    diff = sorted(k for k in set(want["files"]) | set(got["files"]) if want["files"].get(k) != got["files"].get(k))
    if diff:
        print(f"MISMATCH: {len(diff)} of {len(want['files'])} files differ, first: {diff[:5]}")
        return 1
    print(f"identical: {len(want['files'])} files, manifest {want['sha256']}")
    return 0


def cmd_autolabel(a) -> int:
    from .real import autolabel

    autolabel(a.photos, a.out, names=a.names.split(","))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="barcodestress", description="Synthetic barcode datasets under hard capture conditions.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="build a dataset from a YAML template")
    g.add_argument("template")
    g.add_argument("--out", required=True)
    g.add_argument("--seed", type=int)
    g.add_argument("--count", type=int)
    g.add_argument("--workers", type=int)
    g.add_argument("--force", action="store_true")
    g.set_defaults(fn=cmd_generate)

    v = sub.add_parser("validate", help="decode every image, check annotations, write the report")
    v.add_argument("dataset")
    v.add_argument("--workers", type=int)
    v.add_argument("--no-report", action="store_true")
    v.set_defaults(fn=cmd_validate)

    r = sub.add_parser("report", help="rebuild the report from validation.json")
    r.add_argument("dataset")
    r.set_defaults(fn=cmd_report)

    f = sub.add_parser("verify", help="regenerate a dataset and compare every file hash")
    f.add_argument("dataset")
    f.add_argument("--workers", type=int)
    f.set_defaults(fn=cmd_verify)

    al = sub.add_parser("autolabel", help="propose YOLO labels for real photos by decoding them")
    al.add_argument("photos")
    al.add_argument("--out", required=True)
    al.add_argument("--names", default="ean13,code128,qr,datamatrix")
    al.set_defaults(fn=cmd_autolabel)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
