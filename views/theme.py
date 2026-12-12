"""Visual layer: stylesheet, page header, the treasury-day rail and status chips.

Tokens
  ink   #13263A  text, sidebar          navy  #1F4E79  primary
  sand  #C8A96A  the single accent      mist  #F4F6F9  surfaces
  line  #E3E8EE  hairlines              slate #5B6878  secondary text
"""
from __future__ import annotations

from html import escape

import streamlit as st

CSS = """
<style>
/* ---------- type ---------- */
@font-face { font-family: "Libertinus Display"; src: url("app/static/fonts/libertinus-display.woff2") format("woff2");
             font-display: swap; }
:root { --ink:#13263A; --navy:#1F4E79; --sand:#C8A96A; --mist:#F4F6F9; --line:#E3E8EE; --slate:#5B6878;
        --ease: cubic-bezier(.2,.7,.2,1); }

[data-testid="stDecoration"] { display:none; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] { max-width: 1320px; padding-top: 4.4rem !important; padding-bottom: 5rem; }

h1, h2, h3, h4 { letter-spacing: -0.005em; }
h4 { margin-top: 1.4rem !important; }
[data-testid="stHeaderActionElements"] { display: none; }
[data-testid="stMetricLabel"] [data-testid="stTooltipIcon"] { opacity: .45; }
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li { line-height: 1.6; }
[data-testid="stCaptionContainer"] { color: var(--slate); }

/* ---------- page header ---------- */
.twb-head { margin: 0 0 1.6rem; }
.twb-title { font-family: "Libertinus Display", "Libertinus Serif", Georgia, serif; font-weight: 400;
             font-size: 2.55rem; line-height: 1.06; letter-spacing: -0.012em; color: var(--ink); margin: 0 0 .55rem; }
.twb-head.hero .twb-title { font-size: clamp(2.4rem, 4.2vw, 3.5rem); }
.twb-lede { color: var(--slate); font-size: 1.04rem; line-height: 1.55; max-width: 74ch; margin: 0; }
.twb-rule { position: relative; height: 1px; background: var(--line); margin-top: 1.3rem; }
.twb-rule::before { content: ""; position: absolute; left: 0; top: -1px; width: 64px; height: 3px; background: var(--sand); }

/* ---------- metrics: frosted-glass cards on a soft colour field ----------
   Glass only reads when something sits behind it, so each metric row gets a faint navy-and-sand field. */
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:first-child [data-testid="stMetric"]):has(> [data-testid="stColumn"]:last-child [data-testid="stMetric"]) {
    position: relative; padding: .85rem; border-radius: 1.25rem; gap: .85rem;
    background:
      radial-gradient(60% 120% at 8% 0%, rgba(31,78,121,.20), transparent 62%),
      radial-gradient(55% 120% at 96% 100%, rgba(200,169,106,.30), transparent 60%),
      radial-gradient(40% 90% at 55% 40%, rgba(110,143,174,.14), transparent 70%),
      linear-gradient(180deg, #F3F5F8, #EEF2F6); }
[data-testid="stMetric"] {
    height: 100%; box-sizing: border-box; padding: 1rem 1.15rem .95rem; border-radius: .95rem;
    background: linear-gradient(180deg, rgba(255,255,255,.72), rgba(255,255,255,.52));
    -webkit-backdrop-filter: blur(18px) saturate(1.4); backdrop-filter: blur(18px) saturate(1.4);
    border: 1px solid rgba(255,255,255,.85);
    box-shadow: 0 0 0 1px rgba(19,38,58,.05), 0 1px 2px rgba(19,38,58,.05), 0 10px 28px -8px rgba(19,38,58,.16),
                inset 0 1px 0 rgba(255,255,255,.9); }
/* cards in one row share a height, even when a label wraps */
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:first-child [data-testid="stMetric"]):has(> [data-testid="stColumn"]:last-child [data-testid="stMetric"]) > [data-testid="stColumn"] { display: flex; flex-direction: column; }
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:first-child [data-testid="stMetric"]):has(> [data-testid="stColumn"]:last-child [data-testid="stMetric"]) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"],
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:first-child [data-testid="stMetric"]):has(> [data-testid="stColumn"]:last-child [data-testid="stMetric"]) > [data-testid="stColumn"] [data-testid="stElementContainer"]:has([data-testid="stMetric"]) { flex: 1 1 auto; height: 100%; }
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:first-child [data-testid="stMetric"]):has(> [data-testid="stColumn"]:last-child [data-testid="stMetric"]) [data-testid="stElementContainer"]:has([data-testid="stMetric"]) > div { height: 100%; }
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
    [data-testid="stMetric"] { background: rgba(255,255,255,.9); } }
@media (prefers-reduced-transparency: reduce) {
    [data-testid="stMetric"] { background: #fff; backdrop-filter: none; -webkit-backdrop-filter: none; } }
[data-testid="stMetricLabel"] p { color: var(--slate); font-size: .86rem; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { white-space: normal !important; overflow: visible !important;
    text-overflow: clip !important; }
[data-testid="stMetricValue"] { font-family: "Libertinus Display", "Libertinus Serif", Georgia, serif;
    font-variant-numeric: lining-nums tabular-nums; color: var(--ink); letter-spacing: -0.01em; }
[data-testid="stMetricDelta"] { font-size: .8rem; }

/* ---------- controls ---------- */
.stButton > button, .stDownloadButton > button, [data-testid="stPageLink"] a {
    transition: background-color .18s var(--ease), border-color .18s var(--ease), color .18s var(--ease); }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
    background: var(--navy); border-color: var(--navy); font-weight: 600; letter-spacing: .005em; }
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
    background: #173C5E; border-color: #173C5E; }
button:focus-visible, a:focus-visible { outline: 2px solid var(--sand) !important; outline-offset: 2px; }
[data-testid="stExpander"] details { border-color: var(--line); }
[data-baseweb="tab-list"] { gap: 1.4rem; }
[data-baseweb="tab"] p { font-size: .95rem; }
[data-testid="stCode"] pre, .stCode pre { border: 1px solid var(--line); }
[data-testid="stAlert"] { border-radius: .55rem; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] { border-right: none; }
[data-testid="stSidebarHeader"] img { opacity: .98; }
[data-testid="stSidebarNav"] a span { font-size: .93rem; }
[data-testid="stSidebarNav"] a[aria-current="page"] { box-shadow: inset 2px 0 0 var(--sand); }
.twb-side-group { font-family: "Libertinus Serif", Georgia, serif; font-size: 1.12rem; line-height: 1.3;
                  color: #F4F6F9; margin: .2rem 0 .35rem; }
.twb-side-note { font-size: .8rem; line-height: 1.5; color: #A9B7C6; margin: 0 0 .9rem; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #A9B7C6 !important; opacity: 1 !important; }
.twb-side-rule { width: 40px; height: 1px; background: var(--sand); margin: .55rem 0 .7rem; }

/* ---------- the treasury day ---------- */
.rail { position: relative; display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 0 .6rem;
        margin: .4rem 0 2.2rem; }
.rail::before, .rail::after { content: ""; position: absolute; top: 2.05rem; height: 1px;
        left: calc(100% / var(--n) / 2); }
.rail::before { right: calc(100% / var(--n) / 2); background: var(--line); }
.rail::after { width: calc((100% - 100% / var(--n)) * var(--p)); background: var(--navy);
        transform-origin: left; animation: draw 1.1s var(--ease) both .15s; }
@keyframes draw { from { transform: scaleX(0); } to { transform: scaleX(1); } }
.stop { position: relative; text-align: center; padding: 0 .25rem; }
.stop .t { font-size: .78rem; color: var(--slate); font-variant-numeric: tabular-nums; letter-spacing: .02em;
           height: 1.35rem; }
.stop .node { width: 13px; height: 13px; border-radius: 50%; margin: .3rem auto .85rem; position: relative; z-index: 1;
              background: #fff; box-shadow: 0 0 0 1px #C3CCD6; }
.stop.done .node { background: var(--navy); box-shadow: 0 0 0 3px #fff, 0 0 0 4px var(--sand); }
.stop.now .node { background: #fff; box-shadow: 0 0 0 2px var(--navy), 0 0 0 7px rgba(200,169,106,.28); }
.stop .n { font-family: "Libertinus Serif", Georgia, serif; font-weight: 600; font-size: 1.02rem; color: var(--ink);
           line-height: 1.25; }
.stop.next .n { color: #7A8796; font-weight: 400; }
.stop .d { font-size: .8rem; color: var(--slate); line-height: 1.4; margin-top: .2rem; }
.rail-note { font-size: .8rem; color: var(--slate); margin: -1.4rem 0 2rem; }
@media (max-width: 960px) {
  .rail { grid-template-columns: repeat(4, 1fr); row-gap: 1.6rem; }
  .rail::before, .rail::after { display: none; }
}
@media (max-width: 560px) { .rail { grid-template-columns: repeat(2, 1fr); } }
@media (prefers-reduced-motion: reduce) { .rail::after { animation: none; } * { transition: none !important; } }

/* the zero-height redirect component takes no space */
[data-testid="stElementContainer"]:has(> iframe[height="0"]), .element-container:has(> iframe[height="0"]),
[data-testid="stElementContainer"]:has(iframe[title="st.iframe"][height="0"]) { display: none; }

/* ---------- credit and disclaimer ---------- */
.twb-foot { margin-top: 4.5rem; padding-top: 1.3rem; border-top: 1px solid var(--line); }
.twb-foot-by { font-family: "Libertinus Serif", Georgia, serif; font-size: 1.02rem; color: var(--ink); margin: 0 0 .45rem; }
.twb-foot p { font-size: .82rem; line-height: 1.6; color: var(--slate); margin: 0; max-width: 92ch; }
.twb-side-by { font-size: .82rem; color: #C9D3DD; margin: 1.6rem 0 0; padding-top: .9rem; border-top: 1px solid #2A4561; }
.twb-side-by b { font-family: "Libertinus Serif", Georgia, serif; font-weight: 400; font-size: 1rem; color: #F4F6F9; }

/* ---------- quiet surfaces ---------- */
.twb-panel { background: var(--mist); border-radius: .8rem; padding: 1.25rem 1.4rem 1.1rem; }
.twb-band { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2.2rem; padding: 1.5rem 1.7rem 1.2rem; margin-bottom: .4rem; }
@media (max-width: 900px) { .twb-band { grid-template-columns: 1fr; gap: .6rem; } }
.twb-panel h5 { font-family: "Libertinus Serif", Georgia, serif; font-weight: 600; font-size: 1.15rem; margin: 0 0 .5rem;
                color: var(--ink); }
.twb-panel p { color: #3E4C5C; font-size: .93rem; line-height: 1.6; margin: 0 0 .55rem; }
</style>
"""


ARCHITECTURE_SVG = """
<svg class="arch" viewBox="0 0 1000 360" role="img" aria-label="Architecture: ERPs send payment runs through middleware
 to the treasury hub, which sends pain.001 to banks and receives pain.002 and statements back">
 <defs>
  <marker id="ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
   <path d="M0,0.8 L7,4 L0,7.2" fill="none" stroke="#8A97A6" stroke-width="1.2"/></marker>
 </defs>
 <style>
  .arch text { font-family: "Source Sans", sans-serif; fill: #13263A; }
  .arch .box { fill: #fff; stroke: #C3CCD6; stroke-width: 1; }
  .arch .mod { fill: #fff; stroke: #1F4E79; stroke-width: 1.1; }
  .arch .hub { fill: #F4F6F9; stroke: #C8A96A; stroke-width: 1.2; }
  .arch .ln { stroke: #8A97A6; stroke-width: 1.1; fill: none; marker-end: url(#ah); }
  .arch .dash { stroke-dasharray: 4 4; }
  .arch .lbl { font-size: 12px; fill: #5B6878; }
  .arch .ttl { font-size: 13px; fill: #5B6878; }
  .arch .nm { font-size: 14.5px; }
  .arch .hn { font-family: "Libertinus Serif", Georgia, serif; font-size: 16px; font-weight: 600; }
 </style>
 <text class="ttl" x="75" y="44" text-anchor="middle">ERPs</text>
 <rect class="box" x="0" y="70" width="150" height="44" rx="10"/><text class="nm" x="75" y="97" text-anchor="middle">SAP S/4HANA</text>
 <rect class="box" x="0" y="160" width="150" height="44" rx="10"/><text class="nm" x="75" y="187" text-anchor="middle">Oracle Fusion</text>
 <rect class="box" x="0" y="250" width="150" height="44" rx="10"/><text class="nm" x="75" y="277" text-anchor="middle">Dynamics 365</text>
 <path class="ln" d="M150,92 H206"/><path class="ln" d="M150,182 H206"/><path class="ln" d="M150,272 H206"/>
 <rect class="box" x="210" y="52" width="130" height="276" rx="12"/>
 <text class="nm" x="275" y="186" text-anchor="middle">Middleware</text>
 <text class="lbl" x="275" y="204" text-anchor="middle">SFTP and API</text>
 <rect class="hub" x="410" y="14" width="282" height="336" rx="16"/>
 <text class="hn" x="430" y="40" fill="#1F4E79" style="fill:#1F4E79">Treasury hub</text>
 <rect class="mod" x="430" y="56" width="242" height="40" rx="10"/><text class="nm" x="551" y="81" text-anchor="middle">Payment factory</text>
 <rect class="mod" x="430" y="116" width="242" height="40" rx="10"/><text class="nm" x="551" y="141" text-anchor="middle">Cash management</text>
 <rect class="mod" x="430" y="176" width="242" height="40" rx="10"/><text class="nm" x="551" y="201" text-anchor="middle">Reconciliation</text>
 <rect class="mod" x="430" y="236" width="242" height="40" rx="10"/><text class="nm" x="551" y="261" text-anchor="middle">GL interface</text>
 <rect class="mod" x="430" y="296" width="242" height="40" rx="10"/><text class="nm" x="551" y="321" text-anchor="middle">Forecast and FX risk</text>
 <path class="ln" d="M551,156 V172"/><path class="ln" d="M551,216 V232"/>
 <path class="ln" d="M340,76 H426"/><text class="lbl" x="383" y="68" text-anchor="middle">payments</text>
 <path class="ln dash" d="M430,256 H344"/><text class="lbl" x="387" y="248" text-anchor="middle">journals</text>
 <path class="ln dash" d="M340,316 H426"/><text class="lbl" x="383" y="308" text-anchor="middle">AP and AR</text>
 <path class="ln" d="M672,68 H846"/><text class="lbl" x="759" y="60" text-anchor="middle">pain.001</text>
 <path class="ln dash" d="M850,86 H676"/><text class="lbl" x="759" y="102" text-anchor="middle">pain.002</text>
 <path class="ln" d="M850,136 H676"/><text class="lbl" x="759" y="128" text-anchor="middle">camt.053, MT940</text>
 <rect class="box" x="850" y="52" width="150" height="128" rx="12"/>
 <text class="nm" x="925" y="80" text-anchor="middle">Banks</text>
 <text class="lbl" x="925" y="110" text-anchor="middle">SWIFT</text>
 <text class="lbl" x="925" y="130" text-anchor="middle">Host-to-host</text>
 <text class="lbl" x="925" y="150" text-anchor="middle">Bank API</text>
</svg>"""


def architecture() -> None:
    # st.html strips inline SVG, so the schematic goes through markdown's raw-HTML path (kept free of blank lines)
    st.markdown(f'<div style="max-width:1040px;margin:.6rem 0 1.2rem">{ARCHITECTURE_SVG.strip()}</div>',
                unsafe_allow_html=True)


CREATOR = "Aqib Ahmed"
DISCLAIMER = (
    "This is an independent demonstration built on a fictional company. Specimen Group and every entity, bank, "
    "person, account, transaction and figure shown here are invented placeholders that represent no real "
    "organisation. Bank identifiers use SWIFT's test-code format, IBANs pass check-digit validation but belong to no "
    "real account, and market rates are illustrative. The workbench is not affiliated with Kyriba, SAP or any bank.")


def footer() -> None:
    st.html(f'<footer class="twb-foot" role="contentinfo"><div class="twb-foot-by">Designed and built by {CREATOR}</div>'
            f'<p>{escape(DISCLAIMER)}</p></footer>')


EMBED_REDIRECT_JS = """
<script>
/* On Streamlit Community Cloud, reopen the app in its official embed view (?embed=true), which drops the hosting
   toolbar (GitHub and Fork buttons). Never runs on localhost, and gives up rather than loop.
   Components run in a sandbox that cannot navigate, so the redirect runs in the app page instead. */
(function () {
  var HOSTS = /%HOSTS%/;
  var app;
  try { app = window.parent; void app.document; } catch (e) { return; }
  if (!HOSTS.test(app.location.hostname)) return;
  var code = "(" + function (stamp) {
    try {
      var top = window.top, url = new URL(top.location.href);
      if (url.searchParams.get("embed") === "true") return;
      var last = +sessionStorage.getItem(stamp) || 0;            // a redirect seconds ago did not stick: stop
      if (Date.now() - last < 15000) return;
      sessionStorage.setItem(stamp, String(Date.now()));
      url.searchParams.set("embed", "true");
      top.location.replace(url.toString());
    } catch (e) { /* the hosting page is cross-origin or forbids it: leave the view as it is */ }
  }.toString() + ")('twb-embed-redirect');";
  var s = app.document.createElement("script");
  s.textContent = code;
  app.document.head.appendChild(s);
})();
</script>"""


def embed_redirect() -> None:
    """Send visitors who open the plain *.streamlit.app address to the embed view."""
    import os

    import streamlit.components.v1 as components
    hosts = r"\.streamlit\.app$"
    if os.environ.get("TWB_EMBED_REDIRECT_TEST"):      # local test hook: treat localhost like Community Cloud
        hosts = r"^localhost$|\.streamlit\.app$"
    components.html(EMBED_REDIRECT_JS.replace("%HOSTS%", hosts), height=0)


def inject_css() -> None:
    st.html(CSS)


def page_header(title: str, lede: str, hero: bool = False) -> None:
    st.html(f'<div class="twb-head{" hero" if hero else ""}"><h1 class="twb-title">{escape(title)}</h1>'
            f'<p class="twb-lede">{escape(lede)}</p><div class="twb-rule"></div></div>')


def day_rail(stops: list[dict]) -> None:
    """stops: dicts with time, name, detail, state in {'done', 'now', 'next'}."""
    n = len(stops)
    done = sum(s["state"] == "done" for s in stops)
    reach = next((i for i, s in enumerate(stops) if s["state"] == "now"), done - 1)   # line runs to the open stage
    progress = 0 if n < 2 else max(0, reach) / (n - 1)
    items = "".join(
        f'<div class="stop {s["state"]}"><div class="t">{escape(s["time"])}</div><div class="node"></div>'
        f'<div class="n">{escape(s["name"])}</div><div class="d">{escape(s["detail"])}</div></div>'
        for s in stops)
    st.html(f'<div class="rail" style="--n:{n};--p:{progress:.3f}" role="list" '
            f'aria-label="The treasury day, {done} of {n} stages complete">{items}</div>')


# status chips for dataframes: (background, text)
_GREEN, _AMBER, _RED, _BLUE, _VIOLET = ("#EAF4EF", "#245F45"), ("#FBF3E4", "#7A5212"), ("#FAEDEC", "#8E2F2A"), \
    ("#EEF3F8", "#1F4E79"), ("#F2EEF6", "#5E4A78")
STATUS_STYLE = {
    "ACCEPTED": _GREEN, "ACCEPTED WITH WARNINGS": _AMBER, "REJECTED": _RED,
    "PENDING APPROVAL": _AMBER, "APPROVED": _GREEN, "BLOCKED": _RED, "COMPLIANCE HOLD": _VIOLET,
    "SENT": _BLUE, "EXECUTED": _GREEN, "REJECTED BY BANK": _RED, "SCHEDULED": _BLUE,
    "MATCHED": _GREEN, "AUTO-POSTED": _BLUE, "EXCEPTION": _RED, "OPEN": _AMBER,
    "Reported": _GREEN, "MISSING / REJECTED": _RED,
}
