"""Shared web styling: liquid glass panels over a blurred backdrop of the dataset's
own frames, inline SVG charts with hover tooltips, and the page shell used by the
validation report, the dataset card and the GitHub Pages site."""

from __future__ import annotations

import html
import re

# Dark-mode categorical slots 1-4 from the dataviz reference palette, validated on
# the glass surface #16181e: all checks pass (worst adjacent CVD dE 11.1, all >= 3:1).
SERIES = {"motion_blur": "#338ced", "perspective": "#e76624", "glare": "#00a888", "low_light": "#d28e05"}
BAR = "#338ced"

CSS = """
:root{
  color-scheme:dark;
  --bg:#0c0e13;
  --glass:rgba(18,20,27,.36);
  --glass-strong:rgba(18,21,28,.72);
  --glass-hi:rgba(255,255,255,.075);
  --rim:rgba(255,255,255,.14);
  --text:#f3f4f6;--text-2:rgba(236,239,244,.74);--text-3:rgba(236,239,244,.54);
  --link:#9ccbff;
  --r-panel:28px;--r-inner:18px;--r-chip:999px;
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;--s8:72px;
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;color:var(--text);font:16px/1.6 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Inter,Roboto,sans-serif;
  -webkit-font-smoothing:antialiased;min-height:100vh}
.backdrop{position:fixed;inset:-40px;z-index:-1;background:var(--bg) center/cover no-repeat;transform:translateZ(0);filter:saturate(1.25) brightness(1.05)}
.backdrop::after{content:"";position:absolute;inset:0;
  background:radial-gradient(120% 90% at 50% 10%,rgba(12,14,19,0),rgba(12,14,19,.55) 75%),linear-gradient(rgba(12,14,19,.12),rgba(12,14,19,.30))}
.wrap{max-width:1120px;margin:0 auto;padding:112px 24px 64px}
a{color:var(--link);text-underline-offset:3px;text-decoration-thickness:1px}
a:focus-visible,button:focus-visible,[tabindex]:focus-visible{outline:2px solid #fff;outline-offset:3px;border-radius:10px}

/* glass */
.glass{position:relative;isolation:isolate;border-radius:var(--r-panel);
  background:linear-gradient(180deg,var(--glass-hi),rgba(255,255,255,.015) 45%),var(--glass);
  -webkit-backdrop-filter:blur(28px) saturate(180%) brightness(.92);backdrop-filter:blur(28px) saturate(180%) brightness(.92);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.28),inset 0 -1px 0 rgba(255,255,255,.05),0 30px 60px -30px rgba(0,0,0,.65)}
.glass::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;
  background:linear-gradient(140deg,rgba(255,255,255,.55),rgba(255,255,255,.10) 30%,rgba(255,255,255,.03) 60%,rgba(255,255,255,.28));
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;
  mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}
.glass::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;z-index:-1;
  background:radial-gradient(80% 60% at 15% 0%,rgba(255,255,255,.10),transparent 60%)}
.panel{padding:var(--s7);margin-top:var(--s5)}
[id]{scroll-margin-top:96px}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media (prefers-reduced-transparency:reduce){
  .glass{background:var(--glass-strong);-webkit-backdrop-filter:none;backdrop-filter:none;background-color:#15181f}
}

/* liquid nav */
.nav{position:fixed;top:16px;left:50%;transform:translateX(-50%);z-index:10;display:flex;align-items:center;gap:var(--s1);
  padding:6px 6px 6px 18px;border-radius:var(--r-chip);white-space:nowrap;max-width:calc(100vw - 24px)}
.nav.lens{-webkit-backdrop-filter:url(#liquid) blur(10px) saturate(180%);backdrop-filter:url(#liquid) blur(10px) saturate(180%)}
.brand{display:flex;align-items:center;gap:10px;color:var(--text);text-decoration:none;font-weight:600;font-size:15px;margin-right:var(--s3)}
.brand svg{display:block}
.nav a.l{color:var(--text-2);text-decoration:none;font-size:14px;padding:8px 12px;border-radius:var(--r-chip);transition:background .2s var(--ease),color .2s var(--ease)}
.nav a.l:hover{color:var(--text);background:rgba(255,255,255,.08)}
.nav a.l[aria-current]{color:var(--text);background:rgba(255,255,255,.10)}

/* buttons */
.btn{display:inline-flex;align-items:center;gap:8px;height:44px;padding:0 20px;border-radius:var(--r-chip);font-weight:600;font-size:15px;
  text-decoration:none;transition:transform .15s var(--ease),background .2s var(--ease)}
.btn:active{transform:scale(.97)}
.btn-primary{color:#0c0e13;background:linear-gradient(180deg,#fff,#e7eaf0);box-shadow:inset 0 -1px 0 rgba(0,0,0,.12),0 8px 24px -10px rgba(255,255,255,.35)}
.btn-primary:hover{background:#fff}
.btn-glass{color:var(--text);background:rgba(255,255,255,.08);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),inset 0 0 0 1px rgba(255,255,255,.14)}
.btn-glass:hover{background:rgba(255,255,255,.14)}
.nav .btn{height:36px;padding:0 14px;font-size:14px}

/* type */
h1{font-size:clamp(36px,5.4vw,60px);line-height:1.04;letter-spacing:-.025em;margin:0;font-weight:700;text-wrap:balance}
h1+p{margin-top:var(--s4)}
h2{font-size:28px;line-height:1.2;letter-spacing:-.015em;margin:0 0 var(--s4);font-weight:650}
h3{font-size:18px;line-height:1.3;margin:var(--s6) 0 var(--s3);font-weight:600}
p{margin:0 0 var(--s4);max-width:68ch;color:var(--text-2)}
.lead{font-size:19px;line-height:1.55;color:var(--text-2);max-width:60ch;margin-top:var(--s5)}
.muted{color:var(--text-3);font-size:14px}
code{font:13.5px/1.5 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;background:rgba(255,255,255,.08);padding:2px 6px;border-radius:6px;color:var(--text)}
pre{margin:var(--s4) 0;padding:var(--s5);border-radius:var(--r-inner);background:rgba(5,6,9,.55);box-shadow:inset 0 0 0 1px rgba(255,255,255,.08);overflow-x:auto}
pre code{background:none;padding:0;font-size:14px;line-height:1.75;color:#dfe3ea}
ul{padding-left:20px;margin:0 0 var(--s4)}li{color:var(--text-2);margin:6px 0;max-width:72ch}
strong{color:var(--text);font-weight:600}

/* tables */
.tbl{overflow-x:auto;margin:var(--s3) 0 var(--s5)}
table{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:15px}
.cols table{width:100%}
th,td{text-align:left;padding:10px 20px 10px 0;border-bottom:1px solid rgba(255,255,255,.08);white-space:nowrap}
th{font-weight:600;color:var(--text-3);font-size:13px}
td{color:var(--text-2)}
tbody tr:last-child td{border-bottom:0}

/* hero */
.hero{padding:var(--s8) var(--s7) var(--s7)}
.cta{display:flex;flex-wrap:wrap;gap:var(--s3);margin-top:var(--s6)}
.figures{display:grid;grid-template-columns:repeat(4,1fr);margin-top:var(--s7);border-top:1px solid rgba(255,255,255,.10);padding-top:var(--s5)}
.figures div{padding-right:var(--s4)}
.figures b{display:block;font-size:34px;line-height:1.1;letter-spacing:-.02em;font-weight:650;font-variant-numeric:tabular-nums}
.figures span{display:block;color:var(--text-3);font-size:14px;margin-top:6px;line-height:1.4}

/* gallery */
.gallery{display:grid;grid-template-columns:repeat(4,1fr);gap:var(--s3);margin-top:var(--s5)}
.shot{position:relative;margin:0;border-radius:var(--r-inner);overflow:hidden;aspect-ratio:4/3;background:#111}
.shot img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s var(--ease)}
.shot:hover img{transform:scale(1.04)}
.shot figcaption{position:absolute;left:10px;bottom:10px;padding:5px 11px;border-radius:var(--r-chip);font-size:12.5px;font-weight:550;
  color:#fff;background:rgba(20,22,28,.45);-webkit-backdrop-filter:blur(14px) saturate(160%);backdrop-filter:blur(14px) saturate(160%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.3),inset 0 0 0 1px rgba(255,255,255,.12)}

/* results */
.charts{display:grid;grid-template-columns:3fr 2fr;gap:var(--s6);margin-top:var(--s5)}
.chart{margin:0}
.chart figcaption{font-weight:600;font-size:15px;margin-bottom:var(--s2)}
.chart svg{width:100%;height:auto;display:block;overflow:visible}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:0 0 var(--s3);padding:0;list-style:none;font-size:13px;color:var(--text-2)}
.legend li{display:flex;align-items:center;gap:8px;margin:0}
.legend i{width:14px;height:3px;border-radius:2px;display:inline-block}
.meter{display:inline-block;vertical-align:middle;width:84px;height:6px;border-radius:3px;background:rgba(255,255,255,.08);margin-left:10px;overflow:hidden}
.meter i{display:block;height:100%;border-radius:3px;background:rgba(236,239,244,.55)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:var(--s7)}
.misreads{list-style:none;padding:0;margin:var(--s3) 0 0}
.misreads li{display:grid;grid-template-columns:auto 1fr;gap:4px 16px;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.08);max-width:none}
.misreads li:last-child{border-bottom:0}
.misreads .k{grid-row:span 2;align-self:center;font-size:12px;color:var(--text-3);padding:4px 10px;border-radius:var(--r-chip);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14);white-space:nowrap}
.misreads .arrow{color:var(--text-3);margin:0 6px}
.steps{counter-reset:s;list-style:none;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:var(--s5) var(--s7);margin:var(--s5) 0 0}
.steps li{counter-increment:s;margin:0;max-width:none;padding-left:44px;position:relative}
.steps li::before{content:counter(s);position:absolute;left:0;top:0;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;
  font-size:13px;font-weight:600;color:var(--text);background:rgba(255,255,255,.1);box-shadow:inset 0 1px 0 rgba(255,255,255,.3)}
.steps b{display:block;color:var(--text);margin-bottom:4px}
.pending{display:flex;gap:14px;align-items:flex-start;padding:var(--s4) var(--s5);border-radius:var(--r-inner);background:rgba(255,255,255,.05);box-shadow:inset 0 0 0 1px rgba(255,255,255,.1)}
.dot{flex:none;width:8px;height:8px;border-radius:50%;background:#d28e05;margin-top:9px;box-shadow:0 0 0 4px rgba(210,142,5,.2)}
footer{margin:var(--s7) 0 0;color:var(--text-3);font-size:13px;display:flex;flex-wrap:wrap;gap:8px 24px;justify-content:space-between}
img.wide{max-width:100%;display:block;border-radius:var(--r-inner);margin:var(--s3) 0 var(--s5)}

/* tooltip */
.tip{position:fixed;z-index:20;pointer-events:none;padding:8px 12px;border-radius:12px;font-size:13px;line-height:1.4;color:var(--text);
  background:rgba(18,20,26,.8);-webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.25),inset 0 0 0 1px rgba(255,255,255,.12),0 12px 30px -10px rgba(0,0,0,.6);
  opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s;font-variant-numeric:tabular-nums}
.tip.on{opacity:1;transform:none}
[data-tip]{cursor:default}
[data-tip]:focus{outline:none}
.hit:hover+.mk,.hit:focus+.mk{r:6}

@media (max-width:860px){
  .panel,.hero{padding:var(--s6) var(--s5)}
  .charts,.cols,.steps{grid-template-columns:1fr}
  .gallery{grid-template-columns:1fr 1fr}
  .figures{grid-template-columns:1fr 1fr;row-gap:var(--s5)}
  .nav a.opt{display:none}
}
@media (max-width:520px){
  .wrap{padding-top:96px}
  .nav{padding-left:14px}.brand span{display:none}
  h1 br{display:none}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""

LIQUID_SVG = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="liquid" x="0" y="0" width="100%" height="100%">
<feTurbulence type="fractalNoise" baseFrequency="0.012 0.03" numOctaves="2" seed="7" result="n"/>
<feGaussianBlur in="n" stdDeviation="2" result="b"/>
<feDisplacementMap in="SourceGraphic" in2="b" scale="22" xChannelSelector="R" yChannelSelector="G"/></filter></svg>"""

SCRIPT = """<script>
(()=>{const n=document.querySelector('.nav');
 if(n&&navigator.userAgentData&&!matchMedia('(prefers-reduced-transparency: reduce)').matches)n.classList.add('lens');
 const t=document.createElement('div');t.className='tip';t.setAttribute('role','status');document.body.appendChild(t);
 const show=(e,el)=>{t.innerHTML=el.dataset.tip;t.classList.add('on');const r=el.getBoundingClientRect();
  const x=e&&e.clientX?e.clientX:r.left+r.width/2, y=e&&e.clientY?e.clientY:r.top;
  const w=t.offsetWidth;t.style.left=Math.min(innerWidth-w-8,Math.max(8,x-w/2))+'px';t.style.top=(y-t.offsetHeight-14)+'px'};
 document.querySelectorAll('[data-tip]').forEach(el=>{
  el.addEventListener('pointermove',e=>show(e,el));el.addEventListener('focus',()=>show(null,el));
  ['pointerleave','blur'].forEach(v=>el.addEventListener(v,()=>t.classList.remove('on')))})})();
</script>"""

MARK = ('<svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><rect x="1" y="1" width="20" height="20" rx="6" '
        'fill="rgba(255,255,255,.12)" stroke="rgba(255,255,255,.4)"/><g fill="#fff"><rect x="5" y="6" width="1.6" height="10"/>'
        '<rect x="8" y="6" width="2.6" height="10"/><rect x="12" y="6" width="1.2" height="10"/><rect x="14.6" y="6" width="2.4" height="10"/></g>'
        '<rect x="3" y="10.6" width="16" height="0.9" fill="#ff6a3d"/></svg>')


def nav(links: list[tuple[str, str, bool]], home: str, github: str, current: str = "") -> str:
    items = "".join(
        f'<a class="l{" opt" if opt else ""}" href="{href}"{" aria-current=page" if label == current else ""}>{label}</a>'
        for label, href, opt in links)
    return (f'<nav class="nav glass" aria-label="Site"><a class="brand" href="{home}">{MARK}<span>BarcodeStress</span></a>'
            f'{items}<a class="btn btn-glass" href="{github}">GitHub</a></nav>')


def shell(title: str, body: str, backdrop: str | None = None, nav_html: str = "", description: str = "") -> str:
    bg = f' style="background-image:url({html.escape(backdrop)})"' if backdrop else ""
    desc = f'<meta name="description" content="{html.escape(description)}">' if description else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title>{desc}<meta name="theme-color" content="#0c0e13">'
            f'<link rel="icon" href="data:image/svg+xml,{_url_svg(MARK)}"><style>{CSS}</style></head>'
            f'<body>{LIQUID_SVG}<div class="backdrop"{bg}></div>{nav_html}<main class="wrap">{body}</main>{SCRIPT}</body></html>')


def _url_svg(svg: str) -> str:
    from urllib.parse import quote

    return quote(svg.replace('width="22" height="22" ', ""))


# ---------------------------------------------------------------- markdown


def _inline(text: str) -> str:
    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def md_to_html(md: str) -> str:
    """Markdown to HTML for the subset the report, card and site use: headings,
    paragraphs, tables, images, fenced code, bullet lists, bold, code, links.
    Each `## ` section becomes its own glass panel."""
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
            out.append('<div class="tbl"><table><thead><tr>' + "".join(f"<th>{_inline(c)}</th>" for c in cells(head))
                       + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in cells(r)) + "</tr>" for r in body)
                       + "</tbody></table></div>")
            table.clear()

    opened = False
    out.append('<section class="glass panel">')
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
            if level == 2:
                out.append('</section><section class="glass panel">')
            out.append(f"<h{level}>{_inline(line[level:].strip())}</h{level}>")
            opened = True
        elif line.startswith("!["):
            flush()
            alt = line[2 : line.index("]")]
            src = line[line.index("(") + 1 : line.rindex(")")]
            out.append(f'<img class="wide" src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy">')
        elif not line.strip():
            flush()
        else:
            if table or items:
                flush()
            para.append(line.strip())
    flush()
    out.append("</section>")
    html_out = "".join(out)
    return html_out.replace('<section class="glass panel"></section>', "") if opened else html_out


# ---------------------------------------------------------------- charts


def _pct(v: float) -> str:
    return f"{v:.0%}"


def line_chart(series: dict[str, list[tuple[int, float, int, int]]], clean: tuple[float, int, int]) -> str:
    """Read rate against severity, one line per condition, all starting at the
    clean read rate. series: name -> [(severity, rate, read, n)]."""
    W, H, L, R, T, B = 620, 300, 44, 118, 14, 40
    x = lambda s: L + s * (W - L - R) / 3  # noqa: E731
    y = lambda v: T + (1 - v) * (H - T - B)  # noqa: E731
    g = []
    for v in (0, .25, .5, .75, 1):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="rgba(255,255,255,{.16 if v == 0 else .07})"/>'
                 f'<text x="{L - 10}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.0%}</text>')
    for s in range(4):
        g.append(f'<text x="{x(s):.1f}" y="{H - B + 22}" text-anchor="middle">{"clean" if s == 0 else s}</text>')
    g.append(f'<text x="{(L + W - R) / 2:.1f}" y="{H - 2}" text-anchor="middle">severity</text>')
    ends = []
    lines, marks = [], []
    for name, pts in series.items():
        c = SERIES[name]
        full = [(0, clean[0], clean[1], clean[2])] + pts
        d = " ".join(f"{'M' if i == 0 else 'L'}{x(s):.1f},{y(v):.1f}" for i, (s, v, _, _) in enumerate(full))
        lines.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>')
        label = name.replace("_", " ")
        for s, v, k, n in pts:
            tip = f"<b>{label}</b>, severity {s}<br>{_pct(v)} read ({k} of {n})"
            marks.append(f'<circle class="hit" cx="{x(s):.1f}" cy="{y(v):.1f}" r="14" fill="transparent" tabindex="0" data-tip="{html.escape(tip)}"/>'
                         f'<circle class="mk" cx="{x(s):.1f}" cy="{y(v):.1f}" r="4.5" fill="{c}" stroke="#16181e" stroke-width="2" pointer-events="none"/>')
        ends.append([y(pts[-1][1]), x(pts[-1][0]), label, c])
    ctip = f"<b>clean</b><br>{_pct(clean[0])} read ({clean[1]} of {clean[2]})"
    marks.append(f'<circle class="hit" cx="{x(0):.1f}" cy="{y(clean[0]):.1f}" r="14" fill="transparent" tabindex="0" data-tip="{html.escape(ctip)}"/>'
                 f'<circle class="mk" cx="{x(0):.1f}" cy="{y(clean[0]):.1f}" r="5" fill="#f3f4f6" stroke="#16181e" stroke-width="2" pointer-events="none"/>')
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 16)
    labels = [f'<text x="{ex + 12:.1f}" y="{ey + 4:.1f}" fill="#e9ebef" font-weight="550">{lab}</text>' for ey, ex, lab, _ in ends]
    legend = '<ul class="legend">' + "".join(
        f'<li><i style="background:{SERIES[n]}"></i>{n.replace("_", " ")}</li>' for n in series) + "</ul>"
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Read rate by capture condition and severity" '
           f'font-size="12" fill="rgba(236,239,244,.6)" font-family="inherit">{"".join(g)}{"".join(lines)}{"".join(marks)}{"".join(labels)}</svg>')
    return f'<figure class="chart"><figcaption>Read rate by capture condition</figcaption>{legend}{svg}</figure>'


def bar_chart(rows: list[tuple[str, float, float, float, int, int]], caption: str) -> str:
    """rows: (label, rate, lo, hi, read, n). One series: one colour, no legend."""
    W, H, L, R, T, B = 380, 300, 44, 8, 14, 40
    n = len(rows)
    band = (W - L - R) / n
    bw = band * 0.56
    y = lambda v: T + (1 - v) * (H - T - B)  # noqa: E731
    g = []
    for v in (0, .25, .5, .75, 1):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="rgba(255,255,255,{.16 if v == 0 else .07})"/>'
                 f'<text x="{L - 10}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.0%}</text>')
    bars = []
    for i, (lab, v, lo, hi, k, cnt) in enumerate(rows):
        cx = L + band * (i + .5)
        x0, top, base = cx - bw / 2, y(v), y(0)
        r = min(4, (base - top) / 2)
        d = (f"M{x0:.1f},{base:.1f} V{top + r:.1f} Q{x0:.1f},{top:.1f} {x0 + r:.1f},{top:.1f} H{x0 + bw - r:.1f} "
             f"Q{x0 + bw:.1f},{top:.1f} {x0 + bw:.1f},{top + r:.1f} V{base:.1f} Z")
        tip = f"<b>Grade {lab}</b><br>{_pct(v)} read ({k} of {cnt})<br>95% CI {_pct(lo)} to {_pct(hi)}"
        bars.append(f'<g tabindex="0" data-tip="{html.escape(tip)}"><rect x="{cx - band / 2:.1f}" y="{T}" width="{band:.1f}" height="{H - T - B}" fill="transparent"/>'
                    f'<path d="{d}" fill="{BAR}"/>'
                    f'<path d="M{cx:.1f},{y(hi):.1f} V{y(lo):.1f} M{cx - 5:.1f},{y(hi):.1f} h10 M{cx - 5:.1f},{y(lo):.1f} h10" '
                    f'stroke="rgba(236,239,244,.7)" stroke-width="1.4" fill="none"/></g>'
                    f'<text x="{cx:.1f}" y="{H - B + 22}" text-anchor="middle" fill="#e9ebef" font-weight="550">{lab}</text>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(caption)}" font-size="12" '
           f'fill="rgba(236,239,244,.6)" font-family="inherit">{"".join(g)}{"".join(bars)}'
           f'<text x="{(L + W) / 2:.1f}" y="{H - 2}" text-anchor="middle">ISO print grade, measured</text></svg>')
    return f'<figure class="chart"><figcaption>{html.escape(caption)}</figcaption>{svg}</figure>'


def meter(v: float) -> str:
    return f'{_pct(v)}<span class="meter" aria-hidden="true"><i style="width:{v * 100:.0f}%"></i></span>'
