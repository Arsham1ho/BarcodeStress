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
  --text:#f3f4f6;--text-2:rgba(236,239,244,.84);--text-3:rgba(236,239,244,.66);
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
td.num{text-align:right;font-variant-numeric:tabular-nums}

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
.story{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}
.story>div{padding:20px 22px;border-radius:var(--r-inner);background:rgba(255,255,255,.05);box-shadow:inset 0 0 0 1px rgba(255,255,255,.10)}
.story h3{margin:0 0 10px;font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)}
.story .big{display:block;font-size:34px;line-height:1.1;letter-spacing:-.02em;font-weight:650;margin-bottom:8px;font-variant-numeric:tabular-nums}
.story p{margin:0;font-size:15px}
.cols ul{margin-top:0}
.cols>*{min-width:0}
.explorer>*{min-width:0}
@media (max-width:860px){.tabs{width:auto}}
mark.hl,strong.hl{color:#fff;font-weight:600;background:linear-gradient(transparent 58%,rgba(255,106,61,.42) 58%);padding:0 2px;border-radius:2px}
.panel.spotlight{outline:1px solid rgba(255,106,61,.45);outline-offset:-1px}
h2[data-tag]::after{content:attr(data-tag);display:inline-block;margin-left:14px;vertical-align:4px;padding:4px 11px;border-radius:999px;font-size:12px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:#ffc2ad;background:rgba(255,106,61,.16);box-shadow:inset 0 0 0 1px rgba(255,106,61,.35)}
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

/* chart interactions */
.chart figcaption span,.heat figcaption span{display:block;font-weight:400;font-size:13px;color:var(--text-3);margin-top:2px}
.legend button{all:unset;display:flex;align-items:center;gap:8px;cursor:pointer;padding:4px 8px;margin:-4px -8px;border-radius:8px;color:var(--text-2)}
.legend button:hover,.legend button:focus-visible{background:rgba(255,255,255,.08);color:var(--text)}
.lc .ln,.lc .pt,.lc .el{transition:opacity .18s var(--ease)}
.lc .dim:not(.band){opacity:.16}
.lc .band{transition:opacity .2s var(--ease)}
.tip span{color:var(--text-3)}
.bar:hover path:first-of-type,.bar:focus path:first-of-type{filter:brightness(1.18)}
.chart.wide{margin-top:var(--s5)}

/* heatmap */
.heat{margin:var(--s6) 0 0}
.heat figcaption{font-weight:600;font-size:15px;margin-bottom:var(--s3)}
.heat table{border-collapse:separate;border-spacing:4px;width:100%;table-layout:fixed}
.heat thead th:first-child,.heat tbody th{width:120px}
.heat th{border:0;padding:6px 12px 6px 0;font-size:13px}
.heat thead th{text-align:center;padding:0 4px 6px}
.heat td{border:0;text-align:center;padding:14px 6px;border-radius:8px;font-weight:600;font-size:14px;cursor:default}
.heat td:focus-visible{outline:2px solid #fff;outline-offset:1px}
.scale{display:flex;align-items:center;gap:3px;margin-top:var(--s3);font-size:12px;color:var(--text-3)}
.scale i{width:36px;height:8px;border-radius:2px;display:block}.scale span{margin:0 6px}

/* explorer */
.explorer{display:grid;grid-template-columns:1.5fr 1fr;gap:var(--s6);align-items:center;margin-top:var(--s5)}
.ex-img{position:relative;margin:0;border-radius:var(--r-inner);overflow:hidden;aspect-ratio:4/3;background:#111;
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.1),0 24px 50px -24px rgba(0,0,0,.7)}
.ex-img img{width:100%;height:100%;object-fit:cover;display:block}
.badge{position:absolute;top:12px;right:12px;padding:6px 12px 6px 28px;border-radius:var(--r-chip);font-size:13px;font-weight:600;color:#fff;
  background:rgba(20,22,28,.5);-webkit-backdrop-filter:blur(14px) saturate(160%);backdrop-filter:blur(14px) saturate(160%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.3),inset 0 0 0 1px rgba(255,255,255,.14)}
.badge::before{content:"";position:absolute;left:11px;top:50%;width:9px;height:9px;margin-top:-4.5px;border-radius:50%}
.badge.ok::before{background:#2fd17c;box-shadow:0 0 0 3px rgba(47,209,124,.25)}
.badge.no::before{background:#ff5a5a;box-shadow:0 0 0 3px rgba(255,90,90,.25)}
.tabs{display:flex;flex-wrap:wrap;gap:6px;padding:5px;border-radius:var(--r-chip);background:rgba(0,0,0,.25);box-shadow:inset 0 0 0 1px rgba(255,255,255,.08);width:max-content;max-width:100%}
.tabs button{all:unset;cursor:pointer;padding:8px 14px;border-radius:var(--r-chip);font-size:14px;color:var(--text-2);transition:background .2s var(--ease),color .2s}
.tabs button:hover{color:var(--text)}
.tabs button[aria-selected=true]{color:#0c0e13;background:linear-gradient(180deg,#fff,#e5e8ee);font-weight:600}
.tabs button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.range{margin-top:var(--s5)}
.range label{display:flex;justify-content:space-between;font-size:14px;color:var(--text-2);margin-bottom:10px}
.range output{color:var(--text);font-weight:600}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:6px;border-radius:3px;background:rgba(255,255,255,.14);outline:none}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:24px;height:24px;border-radius:50%;background:linear-gradient(180deg,#fff,#dfe3ea);
  box-shadow:0 2px 8px rgba(0,0,0,.4),inset 0 -1px 0 rgba(0,0,0,.15);cursor:grab}
input[type=range]::-moz-range-thumb{width:24px;height:24px;border:0;border-radius:50%;background:#fff;box-shadow:0 2px 8px rgba(0,0,0,.4)}
input[type=range]:focus-visible{outline:2px solid #fff;outline-offset:6px}
.ticks{display:flex;justify-content:space-between;font-size:12px;color:var(--text-3);margin-top:8px}

/* pipeline */
.pipe{list-style:none;padding:0;margin:var(--s5) 0 0;display:grid;grid-template-columns:repeat(5,1fr);gap:var(--s3);counter-reset:p}
.pipe li{margin:0;max-width:none;counter-increment:p}
.pipe figure{margin:0;border-radius:14px;overflow:hidden;aspect-ratio:4/3;background:#111;box-shadow:inset 0 0 0 1px rgba(255,255,255,.1)}
.pipe img{width:100%;height:100%;object-fit:cover;display:block}
.pipe b{display:flex;align-items:center;gap:8px;color:var(--text);font-size:15px;margin:12px 0 4px}
.pipe b::before{content:counter(p);width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:12px;
  background:rgba(255,255,255,.1);box-shadow:inset 0 1px 0 rgba(255,255,255,.3)}
.pipe span{display:block;font-size:13.5px;line-height:1.45;color:var(--text-3)}

/* grade ladder */
.ladder{display:grid;grid-template-columns:repeat(5,1fr);gap:var(--s3);margin-top:var(--s5)}
.rung{border-radius:var(--r-inner);padding:var(--s3);background:rgba(255,255,255,.04);box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.rung img{width:100%;display:block;border-radius:8px;background:#e0e0e0}
.rung h4{display:flex;align-items:baseline;justify-content:space-between;margin:12px 0 8px;font-size:15px}
.rung h4 b{font-size:28px;line-height:1;letter-spacing:-.02em}
.rung dl{display:grid;grid-template-columns:1fr auto;gap:3px 8px;margin:0;font-size:12.5px;font-variant-numeric:tabular-nums}
.rung dt{color:var(--text-3)}.rung dd{margin:0;color:var(--text-2);text-align:right}
.rung .why{font-size:12px;color:var(--text-3);margin:8px 0 0;line-height:1.4}

/* copy button */
pre{position:relative}
.copy{position:absolute;top:10px;right:10px;font:600 12px/1 inherit;font-family:inherit;color:var(--text-2);padding:7px 11px;border:0;border-radius:var(--r-chip);
  background:rgba(255,255,255,.08);box-shadow:inset 0 0 0 1px rgba(255,255,255,.14);cursor:pointer}
.copy:hover{color:var(--text);background:rgba(255,255,255,.14)}
.section-lead{display:flex;justify-content:space-between;align-items:flex-end;gap:var(--s5);flex-wrap:wrap}
.section-lead p{margin-bottom:0}
.kicker{font-size:13px;color:var(--text-3);font-variant-numeric:tabular-nums}

@media (max-width:980px){.pipe{grid-template-columns:repeat(3,1fr)}.ladder{grid-template-columns:repeat(3,1fr)}}
@media (max-width:860px){.explorer{grid-template-columns:1fr}}
@media (max-width:560px){.pipe,.ladder{grid-template-columns:1fr 1fr}.heat td{min-width:64px;padding:10px 4px}}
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

# hover definitions for technical words (first use per section)
GLOSSARY = r"""<style>
.gt{border-bottom:1.5px dotted rgba(255,106,61,.8);cursor:help;text-decoration:none}
.gt:hover,.gt:focus{color:#ffb08f;outline:none}
.gtip{position:fixed;z-index:30;max-width:340px;padding:12px 14px;border-radius:14px;font-size:14px;line-height:1.45;color:var(--text,#f2f3f5);
  background:rgba(18,20,26,.92);-webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);pointer-events:none;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.22),inset 0 0 0 1px rgba(255,255,255,.12),0 14px 34px -10px rgba(0,0,0,.7);
  opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s}
.gtip.on{opacity:1;transform:none}
.gtip b{display:block;color:#ff8a5f;font-size:13px;letter-spacing:.02em;margin-bottom:4px}
</style>
<script>
(()=>{
const G=[
["IoU","Intersection over Union","How much two boxes overlap, from 0 to 1: the shared area divided by the total area. 1 means the same box. LabelLens flags a label when it overlaps the detector's box too little."],
["mAP50","mean Average Precision at IoU 0.5","A 0 to 1 score for a detector: it counts a box as found when it overlaps the true box by at least half. 0.95 means almost every barcode found, with very few false boxes."],
["mAP","mean Average Precision","The standard 0 to 1 score for object detectors: how well they find objects with correctly placed boxes, averaged over classes."],
["precision","Precision","Of the warnings it gives, how many are right. 96% means 96 of every 100 warnings are real errors."],
["recall","Recall","Of all the real errors, how many it found. 99% means it missed about 1 in 100."],
["YOLO","YOLO (You Only Look Once)","A fast family of object detection models. It looks at the image once and returns boxes with a class. Also a label format: one text file per image."],
["COCO","COCO format","A common dataset format: one JSON file listing the images, the boxes and the categories."],
["EAN-13","EAN-13","The 13-digit barcode on most retail products in Europe. The last digit is a check digit."],
["UPC-E","UPC-E","A short 8-digit version of the US UPC barcode, used on small packages."],
["Code 128","Code 128","A dense 1D barcode that holds letters and digits. Common on shipping labels and in warehouses."],
["QR","QR code","A square 2D code with three corner squares. It holds text or links and can survive some damage thanks to error correction."],
["Data Matrix","Data Matrix","A small square 2D code with an L-shaped border, common on medicine, electronics and parts."],
["check digit","Check digit","The last digit, calculated from the others. It catches most single mistakes, but a wrong read can still pass it by chance."],
["quiet zone","Quiet zone","The empty margin around a barcode. If something is printed into it, a scanner may not find where the code starts."],
["ISO/IEC 15416","ISO/IEC 15416","The standard that grades the print quality of 1D barcodes from A (best) to F (fail)."],
["print grade","Print grade","The A to F quality score of a printed barcode, from the ISO standard. Worse grades read less often."],
["zxing-cpp","zxing-cpp","A free open-source barcode reading library (C++ with Python bindings). It is not Scandit's engine."],
["decoder","Decoder","Software that reads the number or text out of a barcode image."],
["detector","Detector","A trained model that finds where objects are in an image and draws a box around each. It finds codes but does not read them."],
["synthetic","Synthetic data","Images made by a program instead of photographed. The right answer is known exactly, like the expected value in a unit test."],
["homography","Homography","A transform that maps a flat rectangle onto a tilted view. Used to place a label on a surface in perspective and move its box with it."],
["perspective","Perspective","Seeing the label at an angle, so the rectangle looks like a trapezoid."],
["read rate","Read rate","The share of images where the decoder returned the correct value."],
["misread","Misread","The decoder returned a value, but the wrong one. Worse than no read, because nobody notices."],
["false alarm","False alarm","A warning where nothing was actually wrong. Too many and people stop trusting the tool. This is what precision measures."],
["annotation","Annotation","The label stored with an image: where the box is and what class it is."],
["dataset card","Dataset card","A short document that says what a dataset contains, how it was made and what its limits are."],
["seed","Seed","The starting number for the random generator. The same seed always gives exactly the same images."],
["deterministic","Deterministic","The same input always gives the same output."],
["gamma","Gamma","A brightness curve that cameras apply. The generator imitates it so images look like phone photos."],
["module","Module","The narrowest bar or space in a barcode. Barcode sizes are measured in modules."],
["polygon","Polygon","The exact four corners of the code. More precise than a box when the code is tilted."],
["threshold","Threshold","A cut-off value: above it, flag; below it, ignore."],
["injected","Injected errors","Mistakes put into the labels on purpose to test the tool. Because you know where they are, you can measure precision and recall."],
["GS1","GS1","The global organisation that issues product numbers and defines retail barcodes like EAN-13."],
["Laplacian","Laplacian","An image filter that reacts to sharp edges. How much it varies is a common sharpness (blur) score."],
["symbol contrast","Symbol contrast","The difference between the darkest bar and the lightest space. Low contrast is hard to read. One of the ISO grade parameters."],
["modulation","Modulation","How evenly the bars and spaces contrast across the code. An ISO grade parameter."],
["defects","Defects","Spots or gaps inside bars and spaces. An ISO grade parameter."],
["decodability","Decodability","How close the bar widths are to the ideal widths. An ISO grade parameter."],
["CC0","CC0","A licence that puts the data in the public domain: anyone can use it, no credit needed."],
["JPEG","JPEG","The lossy image format phones save. Its compression adds small block artefacts that can confuse a reader."],
["glare","Glare","A bright reflection that washes out part of the code. In BarcodeStress, the hardest condition."],
["blur","Blur","Soft edges from motion or bad focus. Bars run into each other."],
["low light","Low light","A dark, noisy image. Harder to read, but much less damaging than glare."]
];
const esc=s=>s.replace(/[.*+?^${}()|[\]\\\/]/g,'\\$&');
const byKey={};G.forEach(g=>byKey[g[0].toLowerCase()]=g);
const re=new RegExp('\\b('+G.map(g=>g[0]).sort((a,b)=>b.length-a.length).map(esc).join('|')+')(s?)\\b','gi');
const SKIP='code,pre,a,button,nav,h1,h2,script,style,svg,textarea,label,select,[data-tip],.gt,.tip,.gtip,.tabs';
const main=document.querySelector('main')||document.body;
const nodes=[];const w=document.createTreeWalker(main,NodeFilter.SHOW_TEXT);
while(w.nextNode()){const n=w.currentNode;if(n.nodeValue.trim()&&!n.parentElement.closest(SKIP))nodes.push(n)}
const seen=new Map();
nodes.forEach(n=>{
  const scope=n.parentElement.closest('section')||main;if(!seen.has(scope))seen.set(scope,new Set());const done=seen.get(scope);
  const s=n.nodeValue;let m,last=0,frag=null;re.lastIndex=0;
  while((m=re.exec(s))){
    const g=byKey[m[1].toLowerCase()];if(!g||done.has(g[0]))continue;
    if(/[A-Z]/.test(g[0])&&m[1]!==g[0])continue;
    done.add(g[0]);frag=frag||document.createDocumentFragment();
    frag.appendChild(document.createTextNode(s.slice(last,m.index)));
    const e=document.createElement('span');e.className='gt';e.tabIndex=0;e.textContent=m[0];e.dataset.g=g[0];frag.appendChild(e);last=m.index+m[0].length;
  }
  if(frag){frag.appendChild(document.createTextNode(s.slice(last)));n.parentNode.replaceChild(frag,n)}
});
const t=document.createElement('div');t.className='gtip';t.setAttribute('role','tooltip');document.body.appendChild(t);
let cur=null;
const show=el=>{const g=byKey[el.dataset.g.toLowerCase()];t.innerHTML='<b></b><span></span>';t.firstChild.textContent=g[1];t.lastChild.textContent=g[2];
  t.classList.add('on');cur=el;const r=el.getBoundingClientRect(),tw=t.offsetWidth,th=t.offsetHeight;
  let x=Math.min(Math.max(8,r.left+r.width/2-tw/2),innerWidth-tw-8),y=r.bottom+8;if(y+th>innerHeight-8)y=r.top-th-8;
  t.style.left=x+'px';t.style.top=y+'px'};
const hide=()=>{t.classList.remove('on');cur=null};
document.querySelectorAll('.gt').forEach(el=>{el.addEventListener('mouseenter',()=>show(el));el.addEventListener('mouseleave',hide);
  el.addEventListener('focus',()=>show(el));el.addEventListener('blur',hide);
  el.addEventListener('click',e=>{e.stopPropagation();cur===el?hide():show(el)})});
document.addEventListener('click',hide);addEventListener('scroll',()=>cur&&hide(),{passive:true});
})();
</script>"""

SCRIPT = """<script>
document.addEventListener('click',e=>{const a=e.target.closest('a[href*="#"]');if(!a||e.metaKey||e.ctrlKey)return;const u=new URL(a.href),p=s=>s.replace(/index\\.html$/,'');if(u.origin!==location.origin||p(u.pathname)!==p(location.pathname))return;const t=document.getElementById(u.hash.slice(1));if(!t)return;e.preventDefault();t.scrollIntoView();history.replaceState(null,'',u.hash)});
(()=>{const n=document.querySelector('.nav');
 if(n&&navigator.userAgentData&&!matchMedia('(prefers-reduced-transparency: reduce)').matches)n.classList.add('lens');
 const t=document.createElement('div');t.className='tip';t.setAttribute('role','status');document.body.appendChild(t);
 const show=(e,el)=>{t.innerHTML=el.dataset.tip;t.classList.add('on');const r=el.getBoundingClientRect();
  const x=e&&e.clientX?e.clientX:r.left+r.width/2, y=e&&e.clientY?e.clientY:r.top;
  const w=t.offsetWidth;t.style.left=Math.min(innerWidth-w-8,Math.max(8,x-w/2))+'px';t.style.top=Math.max(8,y-t.offsetHeight-14)+'px'};
 document.querySelectorAll('[data-tip]').forEach(el=>{
  el.addEventListener('pointermove',e=>show(e,el));el.addEventListener('focus',()=>show(null,el));
  ['pointerleave','blur'].forEach(v=>el.addEventListener(v,()=>t.classList.remove('on')))});
 document.querySelectorAll('[data-chart=lines]').forEach(f=>{
  const set=s=>{f.dataset.focus=s||'';f.querySelectorAll('[data-s]').forEach(el=>el.classList.toggle('dim',!!s&&el.dataset.s!==s));
   f.querySelectorAll('.band').forEach(b=>b.setAttribute('opacity',b.dataset.s===s?.18:0))};
  f.querySelectorAll('.lg').forEach(b=>{['pointerenter','focus'].forEach(v=>b.addEventListener(v,()=>set(b.dataset.s)));
   ['pointerleave','blur'].forEach(v=>b.addEventListener(v,()=>set('')))});
  f.querySelectorAll('.pt').forEach(p=>{p.addEventListener('pointerenter',()=>set(p.dataset.s));p.addEventListener('pointerleave',()=>set(''))})});
 document.querySelectorAll('.explorer').forEach(x=>{
  const data=JSON.parse(x.querySelector('script[type="application/json"]').textContent);
  const img=x.querySelector('.ex-img img'),badge=x.querySelector('.badge'),range=x.querySelector('input'),out=x.querySelector('output');
  let cond=x.querySelector('[role=tab][aria-selected=true]').dataset.c;
  Object.values(data).flat().forEach(f=>{const i=new Image();i.src=f[1]});
  const draw=()=>{const s=+range.value,f=s===0?data.clean[0]:data[cond][s-1];img.src=f[1];
   img.alt=(s===0?'clean':cond.replace('_',' ')+' severity '+s);out.textContent=s===0?'clean':'severity '+s;
   badge.textContent=f[2]?'Decoded':'Not read';badge.className='badge '+(f[2]?'ok':'no')};
  x.querySelectorAll('[role=tab]').forEach(b=>b.addEventListener('click',()=>{
   x.querySelectorAll('[role=tab]').forEach(o=>o.setAttribute('aria-selected',o===b));cond=b.dataset.c;
   if(+range.value===0)range.value=2;draw()}));
  range.addEventListener('input',draw);draw()});
 document.querySelectorAll('pre').forEach(p=>{const b=document.createElement('button');b.type='button';b.className='copy';
  b.textContent='Copy';b.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(p.innerText.replace(/Copy(ed)?$/,'').trim());
  b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1600)}catch(e){b.textContent='Select and copy'}});p.appendChild(b)});
})();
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


# Tab and home-screen icons: a solid tile so the mark stays visible on light and dark tab bars.
FAVICON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#12151c"/><rect x="2" y="2" width="60" height="60" rx="12" fill="none" stroke="#ffffff" stroke-opacity=".18" stroke-width="2"/><g fill="#fff"><rect x="13" y="15" width="5" height="34" rx="1"/><rect x="22" y="15" width="9" height="34" rx="1"/><rect x="35" y="15" width="4" height="34" rx="1"/><rect x="43" y="15" width="8" height="34" rx="1"/></g><rect x="8" y="29.5" width="48" height="5" rx="2.5" fill="#ff6a3d"/></svg>'
FAVICON_PNG32 = 'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAADLUlEQVRYhe2XS2vUUBiG35NJchInUTvXdkatN6gKShcuBAVBFEWsC7UtKIL6AxQXuhIXLlzorj+gIoLQ0ha8IIgiiOJKNwpaUPHCTLSZzrROGpNMbi7aiWnaouB03PRZ5eM8yffmcpIcghDZbDbjMcI5OS53cRy7wff9ZWgAPvDTdd0P2pR2j/HMvrGxMbU+RuobiXS+O51K9yeSLZJlWjBMsxG9A0RBABUoKuWJqdJ46XSlVBwKAiTS+e58Pj/AcxwpKgpqNbuhzetQnkcu1wbbcfxCodBTKRWHSDabzaxMtH2UpLj0+ctX+L6/KM3rEEKwtn0NNE3TlEl1A+MxwrlEskUqKsqiNwcA3/ehKN+QTCVlkdCzjByXD1umtWiXfT6sWg2WaUGW5MMMx7HrGv3A/Q2GaYJj2fUsCOKe580RtmzehH1796Ba1XDj5i0AwJlTJyHLcuA8evwEb9+NBm60jnphPM8DCCR2oYRdhw7i4oXzABAEuH7t6ixHEAS8fTcauNE66s0Hs1CAZrEUYCnAnFmwgmewdSVFu6ECoy8BALsz4vTgTF2n3VCxOyMGbrQOe7syIt5MWvhRmz3lSceWTh8ASqVxAMCL/avQsZxr4Dn+ZrRqY+fDAgAgnU4BaPIt8DH3WzPnFhx4omBbC8XxnqPo7TkKADhy7DgAYGTo9ix3YHAYA4PD6J1xo3XYuz04jNcT1p8DVG0Pz1UDO8UMsGk7AOCpakwPztR1vojP8FQ1sGPGjdZh73n9GBH++yxYCrAUYMH/gXv3H4AKNHhBAcCly1eCF0jdCbvROurNB+nY3KkxMUYKrRWaQmtrFq7jaIxtO59EQWhqcwAQKIXtuJ8YTdfuUoGC8nzTmlOeBxUopnTtDsN4Zl+lPDGVy7WBEPLnvf8RQghyuTaUxytVA3ZfTNd13Sex95IkdScTLcT4acB13UVpTnkeq1evQs22fVVVT0x+L74KL06PpVOp/kQyIVumBdOy4NhOQxqzHAuBUlCBojxeqZYr5dNltTAChFbHACC1tqZFQs9KktzFxWIbY2ws3ogAruPqtut+0HXtrgG7T1OUYG7/ApMZZedDN6+ZAAAAAElFTkSuQmCC'
FAVICON_PNG180 = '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'
def favicon_tags() -> str:
    return (f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,{_url_svg(FAVICON_SVG)}">'
            f'<link rel="icon" type="image/png" sizes="32x32" href="data:image/png;base64,{FAVICON_PNG32}">'
            f'<link rel="apple-touch-icon" href="data:image/png;base64,{FAVICON_PNG180}">')


def shell(title: str, body: str, backdrop: str | None = None, nav_html: str = "", description: str = "") -> str:
    bg = f' style="background-image:url({html.escape(backdrop)})"' if backdrop else ""
    desc = f'<meta name="description" content="{html.escape(description)}">' if description else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title>{desc}<meta name="theme-color" content="#0c0e13">'
            f'{favicon_tags()}<style>{CSS}</style></head>'
            f'<body>{LIQUID_SVG}<div class="backdrop"{bg}></div>{nav_html}<main class="wrap">{body}</main>{SCRIPT}{GLOSSARY}</body></html>')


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


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, c - h), min(1.0, c + h)


def _grid(L, R, W, y, ticks=(0, .25, .5, .75, 1), fmt=lambda v: f"{v:.0%}"):
    out = []
    for v in ticks:
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="rgba(255,255,255,{.18 if v == ticks[0] else .07})"/>'
                   f'<text x="{L - 10}" y="{y(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>')
    return "".join(out)


def line_chart(series: dict[str, list[tuple[int, float, int, int]]], clean: tuple[float, int, int]) -> str:
    """Read rate against severity, one line per condition, all starting at the
    clean read rate. Hovering or focusing a legend item isolates its series and
    shows its 95% Wilson band. series: name -> [(severity, rate, read, n)]."""
    W, H, L, R, T, B = 640, 320, 46, 112, 14, 44
    x = lambda s: L + s * (W - L - R) / 3  # noqa: E731
    y = lambda v: T + (1 - v) * (H - T - B)  # noqa: E731
    g = [_grid(L, R, W, y)]
    for s in range(4):
        g.append(f'<text x="{x(s):.1f}" y="{H - B + 22}" text-anchor="middle">{"clean" if s == 0 else s}</text>')
    g.append(f'<text x="{(L + W - R) / 2:.1f}" y="{H - 4}" text-anchor="middle">severity</text>')
    bands, lines, marks, ends = [], [], [], []
    for name, pts in series.items():
        c = SERIES[name]
        full = [(0, clean[0], clean[1], clean[2])] + pts
        lo_hi = [_wilson(k, n) for _, _, k, n in full]
        top = " ".join(f"{x(s):.1f},{y(hi):.1f}" for (s, *_), (_, hi) in zip(full, lo_hi))
        bot = " ".join(f"{x(s):.1f},{y(lo):.1f}" for (s, *_), (lo, _) in reversed(list(zip(full, lo_hi))))
        bands.append(f'<polygon class="band" data-s="{name}" points="{top} {bot}" fill="{c}" opacity="0"/>')
        d = " ".join(f"{'M' if i == 0 else 'L'}{x(s):.1f},{y(v):.1f}" for i, (s, v, _, _) in enumerate(full))
        lines.append(f'<path class="ln" data-s="{name}" d="{d}" fill="none" stroke="{c}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>')
        label = name.replace("_", " ")
        for (s, v, k, n), (lo, hi) in zip(pts, lo_hi[1:]):
            tip = f"<b>{label}</b> · severity {s}<br>{_pct(v)} read ({k} of {n})<br><span>95% CI {_pct(lo)} to {_pct(hi)}</span>"
            marks.append(f'<g class="pt" data-s="{name}"><circle class="hit" cx="{x(s):.1f}" cy="{y(v):.1f}" r="14" fill="transparent" tabindex="0" data-tip="{html.escape(tip)}"/>'
                         f'<circle class="mk" cx="{x(s):.1f}" cy="{y(v):.1f}" r="4.5" fill="{c}" stroke="#16181e" stroke-width="2" pointer-events="none"/></g>')
        ends.append([y(pts[-1][1]), x(pts[-1][0]), label, name])
    ctip = f"<b>clean</b><br>{_pct(clean[0])} read ({clean[1]} of {clean[2]})"
    marks.append(f'<circle class="hit" cx="{x(0):.1f}" cy="{y(clean[0]):.1f}" r="14" fill="transparent" tabindex="0" data-tip="{html.escape(ctip)}"/>'
                 f'<circle cx="{x(0):.1f}" cy="{y(clean[0]):.1f}" r="5" fill="#f3f4f6" stroke="#16181e" stroke-width="2" pointer-events="none"/>')
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 16)
    labels = [f'<text class="el" data-s="{key}" x="{ex + 12:.1f}" y="{ey + 4:.1f}" fill="#e9ebef" font-weight="550">{lab}</text>'
              for ey, ex, lab, key in ends]
    legend = '<ul class="legend" role="list">' + "".join(
        f'<li><button type="button" class="lg" data-s="{n}" aria-label="Highlight {n.replace("_", " ")}"><i style="background:{SERIES[n]}"></i>{n.replace("_", " ")}</button></li>'
        for n in series) + "</ul>"
    svg = (f'<svg class="lc" viewBox="0 0 {W} {H}" role="img" aria-label="Read rate by capture condition and severity" '
           f'font-size="12" fill="rgba(236,239,244,.6)" font-family="inherit">{"".join(g)}{"".join(bands)}{"".join(lines)}{"".join(marks)}{"".join(labels)}</svg>')
    return (f'<figure class="chart" data-chart="lines"><figcaption>Read rate by capture condition'
            f'<span>hover a condition for its 95% interval</span></figcaption>{legend}{svg}</figure>')


def bar_chart(rows: list[tuple[str, float, float, float, int, int]], caption: str, note: str = "") -> str:
    """rows: (label, rate, lo, hi, read, n). One series: one colour, no legend."""
    W, H, L, R, T, B = 400, 320, 46, 8, 14, 58
    n = len(rows)
    band = (W - L - R) / n
    bw = band * 0.56
    y = lambda v: T + (1 - v) * (H - T - B)  # noqa: E731
    g = [_grid(L, R, W, y)]
    bars = []
    for i, (lab, v, lo, hi, k, cnt) in enumerate(rows):
        cx = L + band * (i + .5)
        x0, top, base = cx - bw / 2, y(v), y(0)
        r = min(4, (base - top) / 2)
        d = (f"M{x0:.1f},{base:.1f} V{top + r:.1f} Q{x0:.1f},{top:.1f} {x0 + r:.1f},{top:.1f} H{x0 + bw - r:.1f} "
             f"Q{x0 + bw:.1f},{top:.1f} {x0 + bw:.1f},{top + r:.1f} V{base:.1f} Z")
        tip = f"<b>Grade {lab}</b><br>{_pct(v)} read ({k} of {cnt})<br><span>95% CI {_pct(lo)} to {_pct(hi)}</span>"
        bars.append(f'<g class="bar" tabindex="0" data-tip="{html.escape(tip)}"><rect x="{cx - band / 2:.1f}" y="{T}" width="{band:.1f}" height="{H - T - B}" fill="transparent"/>'
                    f'<path d="{d}" fill="url(#barfill)"/>'
                    f'<path d="M{cx:.1f},{y(hi):.1f} V{y(lo):.1f} M{cx - 5:.1f},{y(hi):.1f} h10 M{cx - 5:.1f},{y(lo):.1f} h10" '
                    f'stroke="rgba(236,239,244,.75)" stroke-width="1.4" fill="none"/></g>'
                    f'<text x="{cx:.1f}" y="{H - B + 21}" text-anchor="middle" fill="#e9ebef" font-weight="600" font-size="13">{lab}</text>'
                    f'<text x="{cx:.1f}" y="{H - B + 37}" text-anchor="middle" font-size="11">n={cnt}</text>')
    defs = (f'<defs><linearGradient id="barfill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BAR}"/>'
            f'<stop offset="1" stop-color="{BAR}" stop-opacity=".55"/></linearGradient></defs>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(caption)}" font-size="12" '
           f'fill="rgba(236,239,244,.6)" font-family="inherit">{defs}{"".join(g)}{"".join(bars)}'
           f'<text x="{(L + W) / 2:.1f}" y="{H - 4}" text-anchor="middle">ISO print grade, measured on the flat label</text></svg>')
    sub = f"<span>{html.escape(note)}</span>" if note else ""
    return f'<figure class="chart"><figcaption>{html.escape(caption)}{sub}</figcaption>{svg}</figure>'


def _seq(v: float) -> str:
    """Single-hue sequential ramp for the dark surface: dim navy to bright blue."""
    lo, hi = (24, 36, 56), (98, 170, 255)
    c = tuple(int(a + (b - a) * v) for a, b in zip(lo, hi))
    return f"rgb{c}"


def heatmap(rows: list[str], cols: list[str], cell: dict, row_label=str, col_label=str) -> str:
    """cell[(row, col)] = (read, n). Read rate as a single-hue ramp, value in each cell."""
    head = "".join(f"<th scope=col>{html.escape(col_label(c))}</th>" for c in cols)
    body = ""
    for r in rows:
        tds = ""
        for c in cols:
            k, n = cell.get((r, c), (0, 0))
            v = k / n if n else 0
            ink = "#0c0e13" if v > .62 else "#f3f4f6"
            tip = f"<b>{html.escape(row_label(r))}, {html.escape(col_label(c))}</b><br>{_pct(v)} read ({k} of {n})"
            tds += (f'<td tabindex="0" data-tip="{html.escape(tip)}" style="background:{_seq(v)};color:{ink}">{_pct(v) if n else ""}</td>')
        body += f"<tr><th scope=row>{html.escape(row_label(r))}</th>{tds}</tr>"
    scale = "".join(f'<i style="background:{_seq(v / 4)}"></i>' for v in range(5))
    return (f'<figure class="heat"><figcaption>Read rate by symbology and condition<span>all severities pooled</span></figcaption>'
            f'<div class="tbl"><table><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            f'<div class="scale" aria-hidden="true"><span>0%</span>{scale}<span>100%</span></div></figure>')


def profile_chart(r: list[float], x_px: int, caption: str) -> str:
    """A scan reflectance profile across the symbol with the global threshold."""
    W, H, L, R, T, B = 1000, 220, 46, 10, 14, 34
    n = len(r)
    rmax, rmin = max(r), min(r)
    gt = rmin + (rmax - rmin) / 2
    x = lambda i: L + i * (W - L - R) / (n - 1)  # noqa: E731
    y = lambda v: T + (1 - v) * (H - T - B)  # noqa: E731
    g = [_grid(L, R, W, y, ticks=(0, .5, 1), fmt=lambda v: f"{v:.1f}")]
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(r))
    area = f"{x(0):.1f},{y(0):.1f} {pts} {x(n - 1):.1f},{y(0):.1f}"
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(caption)}" font-size="12" fill="rgba(236,239,244,.6)" font-family="inherit">'
           f'<defs><linearGradient id="prof" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BAR}" stop-opacity=".35"/>'
           f'<stop offset="1" stop-color="{BAR}" stop-opacity="0"/></linearGradient></defs>{"".join(g)}'
           f'<polygon points="{area}" fill="url(#prof)"/><polyline points="{pts}" fill="none" stroke="{BAR}" stroke-width="1.6" stroke-linejoin="round"/>'
           f'<line x1="{L}" x2="{W - R}" y1="{y(gt):.1f}" y2="{y(gt):.1f}" stroke="#f3f4f6" stroke-dasharray="5 5" stroke-width="1.2"/>'
           f'<text x="{L}" y="{H - 8}">quiet zone</text><text x="{W - R}" y="{H - 8}" text-anchor="end">quiet zone</text>'
           f'<text x="{(L + W) / 2:.0f}" y="{H - 8}" text-anchor="middle">position across the symbol ({x_px} px per module)</text></svg>')
    return f'<figure class="chart wide"><figcaption>{html.escape(caption)}<span>reflectance through the middle of the bars, 0 = black, 1 = white; dashed line: global threshold, halfway between Rmax and Rmin</span></figcaption>{svg}</figure>'


def meter(v: float) -> str:
    return f'{_pct(v)}<span class="meter" aria-hidden="true"><i style="width:{v * 100:.0f}%"></i></span>'
