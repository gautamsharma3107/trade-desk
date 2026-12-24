"""Enterprise look: Inter, a neutral slate palette, bordered white cards, a left navigation rail,
compact page headers with status chips, and matching light and dark appearance.

The light and dark Streamlit themes live in .streamlit/config.toml. Custom HTML here reads colours
from CSS variables (--td-*), which apply() fills in for the appearance the browser asked for.
"""
from __future__ import annotations

import html as _html
import re

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Signal colours (mid tones that read on light and dark backgrounds).
BLUE = "#2563EB"
GREEN = "#16A34A"
RED = "#DC2626"
ORANGE = "#D97706"
PURPLE = "#7C3AED"
TEAL = "#0891B2"
MUTED = "#64748B"
ACCENT = BLUE
# Older names, kept so every page keeps working.
AMBER = ORANGE
GRID = "rgba(100,116,139,0.18)"
FILL = "rgba(100,116,139,0.08)"
HIGHLIGHT = "rgba(37,99,235,0.10)"  # row highlight for "your stock" in tables

FONT = ('"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif')
MONO = '"JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace'

PALETTES = {
    "light": {"bg": "#F6F7F9", "surface": "#FFFFFF", "surface2": "#F8FAFC", "border": "#E2E8F0",
              "border2": "#CBD5E1", "text": "#0F172A", "text2": "#334155", "muted": "#64748B",
              "accent": "#2563EB", "accent-soft": "rgba(37,99,235,.10)", "up": "#15803D", "dn": "#DC2626",
              "up-soft": "rgba(22,163,74,.10)", "dn-soft": "rgba(220,38,38,.09)", "warn": "#B45309",
              "warn-soft": "rgba(217,119,6,.12)", "shadow": "0 1px 2px rgba(15,23,42,.04), 0 1px 3px rgba(15,23,42,.06)"},
    "dark": {"bg": "#0B0F17", "surface": "#111723", "surface2": "#0E131D", "border": "#1F2937",
             "border2": "#334155", "text": "#E5E7EB", "text2": "#CBD5E1", "muted": "#94A3B8",
             "accent": "#60A5FA", "accent-soft": "rgba(96,165,250,.14)", "up": "#4ADE80", "dn": "#F87171",
             "up-soft": "rgba(74,222,128,.12)", "dn-soft": "rgba(248,113,113,.12)", "warn": "#FBBF24",
             "warn-soft": "rgba(251,191,36,.14)", "shadow": "0 1px 2px rgba(0,0,0,.4)"},
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap');
:root { %(vars)s }
html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, [data-testid="stMetricValue"], [data-testid="stSidebar"] {
  font-family: %(font)s !important; -webkit-font-smoothing: antialiased; }
.stApp { font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1, "cv11" 1; }
.stApp, [data-testid="stMain"] { background: var(--td-bg) !important; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1360px; }
header[data-testid="stHeader"] { background: transparent; }

/* Typography: compact, product-grade hierarchy */
.stApp h1 { font-size: 1.55rem !important; font-weight: 650 !important; letter-spacing: -0.02em; padding: 0 !important; }
.stApp h2 { font-size: 1.2rem !important; font-weight: 650 !important; letter-spacing: -0.01em; padding-top: 1rem !important; }
.stApp h3 { font-size: 1rem !important; font-weight: 600 !important; padding-top: 1.1rem !important; padding-bottom: .35rem !important; }
.stApp h4 { font-size: .78rem !important; font-weight: 600 !important; text-transform: uppercase; letter-spacing: .06em;
  color: var(--td-muted) !important; padding: .8rem 0 .35rem 0 !important; }
[data-testid="stCaptionContainer"] { color: var(--td-muted) !important; }

/* Sidebar: navigation rail */
[data-testid="stSidebar"] { border-right: 1px solid var(--td-border); }
[data-testid="stSidebarHeader"] { padding-bottom: .5rem; }
[data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"] { font-size: .7rem; font-weight: 600; text-transform: uppercase;
  letter-spacing: .08em; color: var(--td-muted); margin-top: .6rem; }
[data-testid="stSidebarNav"] a { border-radius: 8px; margin: 1px 0; }
[data-testid="stSidebarNav"] a span { font-size: .9rem; font-weight: 500; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: var(--td-accent-soft); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color: var(--td-accent) !important; font-weight: 600; }
[data-testid="stSidebarUserContent"] { padding-top: .6rem; }
.td-acct { border: 1px solid var(--td-border); background: var(--td-surface); border-radius: 10px; padding: 12px 14px;
  margin-bottom: 10px; box-shadow: var(--td-shadow); }
.td-acct .h { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: .88rem; color: var(--td-text); }
.td-acct .s { color: var(--td-muted); font-size: .78rem; margin-top: 3px; line-height: 1.4; }
.td-dot { width: 8px; height: 8px; border-radius: 50%%; display: inline-block; flex: none; }
.td-dot.on { background: var(--td-up); box-shadow: 0 0 0 3px var(--td-up-soft); }
.td-dot.off { background: var(--td-warn); box-shadow: 0 0 0 3px var(--td-warn-soft); }

/* Page header */
.td-crumb { font-size: .74rem; font-weight: 600; text-transform: uppercase; letter-spacing: .08em; color: var(--td-muted);
  margin-bottom: 2px; }
.td-sub { color: var(--td-muted); font-size: .9rem; margin: 4px 0 0 0; line-height: 1.45; }
.td-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 2px 0; }
.td-chip { display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--td-border); background: var(--td-surface);
  border-radius: 999px; padding: 3px 10px; font-size: .74rem; font-weight: 500; color: var(--td-text2); white-space: nowrap; }
.td-chip.live { color: var(--td-up); border-color: var(--td-up-soft); background: var(--td-up-soft); }
.td-chip.sample { color: var(--td-warn); border-color: var(--td-warn-soft); background: var(--td-warn-soft); }
.td-chip.closed { color: var(--td-muted); }
.td-headrule { border: none; border-top: 1px solid var(--td-border); margin: 14px 0 6px 0; }

/* Cards: bordered surfaces */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {
  border-radius: 10px; background: var(--td-surface); border-color: var(--td-border) !important; box-shadow: var(--td-shadow); }
[data-testid="stExpander"] details { border-radius: 10px; background: var(--td-surface); border-color: var(--td-border); }
[data-testid="stExpander"] summary p { font-weight: 500; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border-radius: 10px; overflow: hidden; border: 1px solid var(--td-border);
  box-shadow: var(--td-shadow); }
[data-testid="stAlert"] > div { border-radius: 10px; }
[data-testid="stPlotlyChart"] { background: var(--td-surface); border: 1px solid var(--td-border); border-radius: 10px;
  padding: 6px 6px 2px 6px; box-shadow: var(--td-shadow); }
.stButton button, .stDownloadButton button, .stLinkButton a, [data-testid="stFormSubmitButton"] button {
  border-radius: 8px !important; font-weight: 500; }
.stTextInput input, .stNumberInput input, [data-baseweb="select"] > div { border-radius: 8px !important; }

/* Metric tiles */
[data-testid="stMetric"] { background: var(--td-surface); border: 1px solid var(--td-border); border-radius: 10px;
  padding: 12px 16px; box-shadow: var(--td-shadow); }
[data-testid="stMetricLabel"] p { color: var(--td-muted) !important; font-size: .76rem !important; font-weight: 500;
  text-transform: uppercase; letter-spacing: .05em; }
[data-testid="stMetricValue"] { font-size: 1.4rem !important; font-weight: 600; letter-spacing: -0.01em; }

/* Tabs inside a page: underline tabs */
.stTabs [role="tablist"] { gap: 18px; border-bottom: 1px solid var(--td-border) !important; overflow-x: auto; }
.stTabs [role="tab"] { height: auto; padding: 8px 2px; background: transparent; }
.stTabs [role="tab"] p { font-size: .88rem; font-weight: 500; color: var(--td-muted); }
.stTabs [role="tab"][aria-selected="true"] p { color: var(--td-text) !important; font-weight: 600; }

/* KPI grid */
.td-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: .4rem 0 1rem 0; }
.td-kpi { background: var(--td-surface); border: 1px solid var(--td-border); border-radius: 10px; padding: 14px 16px;
  box-shadow: var(--td-shadow); min-width: 0; }
.td-kpi .lbl { color: var(--td-muted); font-size: .72rem; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; }
.td-kpi .val { font-size: 1.45rem; font-weight: 650; letter-spacing: -0.015em; margin-top: 4px; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; color: var(--td-text); }
.td-kpi .val.up { color: var(--td-up); } .td-kpi .val.dn { color: var(--td-dn); }
.td-kpi .sub { font-size: .78rem; margin-top: 2px; color: var(--td-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.td-kpi.primary { border-left: 3px solid var(--td-accent); }

/* Ticker strip: time, market status and indices */
.td-bar { display: flex; flex-wrap: wrap; gap: 0; margin: .2rem 0 1rem 0; background: var(--td-surface);
  border: 1px solid var(--td-border); border-radius: 10px; box-shadow: var(--td-shadow); overflow: hidden; }
.td-bar .cell { padding: 8px 14px; min-width: 96px; line-height: 1.3; border-right: 1px solid var(--td-border); }
.td-bar .cell:last-child { border-right: none; }
.td-bar .lbl { display: block; color: var(--td-muted); font-size: .68rem; font-weight: 600; text-transform: uppercase;
  letter-spacing: .05em; white-space: nowrap; }
.td-bar .val { display: block; font-size: .9rem; font-weight: 600; white-space: nowrap; color: var(--td-text); }
.td-bar .up { color: var(--td-up); } .td-bar .dn { color: var(--td-dn); } .td-bar .amb { color: inherit; }

/* Portfolio summary card (kept for older markup) */
.td-hero { background: var(--td-surface); border: 1px solid var(--td-border); border-radius: 10px; padding: 18px 20px;
  margin: .2rem 0 1rem 0; box-shadow: var(--td-shadow); }
.td-hero .lbl { color: var(--td-muted); font-size: .74rem; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; }
.td-hero .big { font-size: 2.1rem; font-weight: 700; letter-spacing: -0.025em; line-height: 1.15; margin: 4px 0 6px 0; }
.td-hero .row { display: flex; flex-wrap: wrap; gap: 6px 22px; font-size: .95rem; font-weight: 500; }
.td-hero .row span.k { color: var(--td-muted); font-weight: 400; margin-left: 4px; }
.up { color: var(--td-up); } .dn { color: var(--td-dn); }
.td-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: .6rem; }
.td-stats > div { background: var(--td-surface); border: 1px solid var(--td-border); border-radius: 10px; padding: 12px 16px; }
.td-stats .lbl { color: var(--td-muted); font-size: .74rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }
.td-stats .val { font-size: 1.2rem; font-weight: 600; white-space: nowrap; }
.td-card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.td-card-head .t { font-size: 1.05rem; font-weight: 650; }
.td-card-head .r { text-align: right; white-space: nowrap; }
.td-phone-only { display: none; }

.td-pill { display: inline-block; padding: 1px 8px; border-radius: 6px; font-size: .72rem; font-weight: 600;
  background: var(--td-accent-soft); color: var(--td-accent); margin-left: 8px; vertical-align: middle;
  letter-spacing: .01em; }
.td-pill.sell { background: var(--td-dn-soft); color: var(--td-dn); }
.td-pill.review { background: var(--td-warn-soft); color: var(--td-warn); }
.td-pill.hold { background: var(--td-up-soft); color: var(--td-up); }

.td-panel { background: var(--td-surface); border: 1px solid var(--td-border); border-left: 3px solid var(--td-accent);
  border-radius: 8px; padding: 12px 16px; margin-bottom: 10px; font-size: .93rem; line-height: 1.55; box-shadow: var(--td-shadow); }
.td-panel .k { color: var(--td-muted); font-size: .72rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }
.td-mini { width: 100%%; box-sizing: border-box; border-collapse: separate; border-spacing: 0; font-size: .86rem; background: var(--td-surface);
  border: 1px solid var(--td-border); border-radius: 10px; overflow: hidden; }
.td-mini td { padding: 7px 10px; border-bottom: 1px solid var(--td-border); }
.td-mini tr:last-child td { border-bottom: none; }
.td-mini td.r { text-align: right; }
.td-src { color: var(--td-muted); font-size: .76rem; margin-top: .4rem; }
.td-foot { color: var(--td-muted); font-size: .74rem; border-top: 1px solid var(--td-border); margin-top: 2.4rem; padding-top: .8rem;
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px; }

@media (max-width: 640px) {
  .block-container { padding-left: .9rem; padding-right: .9rem; padding-top: 3.2rem; }
  .td-bar .cell { min-width: 0; padding: 6px 10px; }
  .td-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .td-kpi { padding: 10px 12px; } .td-kpi .val { font-size: 1.1rem; }
  .td-hero .big { font-size: 1.8rem; }
  .td-stats { gap: 8px; } .td-stats > div { padding: 10px 12px; }
  .td-stats .val { font-size: 1rem; }
  .td-phone-only { display: block; color: var(--td-muted); font-size: .8rem; margin: .4rem 0 .2rem 0; }
  [data-testid="stMetricValue"] { font-size: 1.2rem !important; }
}
</style>
"""

_KEEP = {"FII", "DII", "PCR", "NSE", "BSE", "IST", "P&L", "OI", "MTF", "LTP", "STCG", "LTCG", "F&O", "GST", "STT"}
_SWAP = {"CHG": "Change", "52W": "52-week", "VOL": "Volume"}


def _label(text: str) -> str:
    """'NEAR 52W HIGH (<3%)' -> 'Near 52-week high (<3%)', keeping acronyms like FII."""
    if text != text.upper():
        return text
    words = [w if w in _KEEP else _SWAP.get(w, w.lower()) for w in text.split(" ")]
    out = " ".join(words)
    return re.sub(r"^[a-z]", lambda m: m.group(0).upper(), out)


def is_dark() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:  # older Streamlit
        return False


def apply() -> None:
    mode = "dark" if is_dark() else "light"
    pal = PALETTES[mode]
    css_vars = " ".join(f"--td-{k}: {v};" for k, v in pal.items())
    st.markdown(CSS % {"vars": css_vars, "font": FONT}, unsafe_allow_html=True)
    tmpl = go.layout.Template()
    tmpl.layout.update(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                       font=dict(family=FONT, size=12, color=pal["text2"]),
                       colorway=[BLUE, TEAL, PURPLE, ORANGE, GREEN, RED, "#DB2777", MUTED],
                       xaxis=dict(gridcolor=GRID, zerolinecolor=pal["border2"], showline=False),
                       yaxis=dict(gridcolor=GRID, zerolinecolor=pal["border2"], showline=False),
                       legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                       hoverlabel=dict(font_family=FONT, bgcolor=pal["surface"], bordercolor=pal["border2"],
                                       font_color=pal["text"]),
                       margin=dict(l=10, r=10, t=30, b=10))
    pio.templates["desk"] = tmpl
    pio.templates.default = "desk"


def color(v: float | None) -> str:
    if v is None or v != v:
        return ""
    return f"color: {GREEN}" if v > 0 else f"color: {RED}" if v < 0 else ""


def bar(cells: list[tuple[str, str, str]]) -> None:
    """A strip of small (label, value, css class) cells."""
    html = "".join(f'<span class="cell"><span class="lbl">{_label(lbl)}</span><span class="val {cls}">{val}</span></span>'
                   for lbl, val, cls in cells)
    st.markdown(f'<div class="td-bar">{html}</div>', unsafe_allow_html=True)


def kpis(cells: list[tuple]) -> None:
    """A responsive grid of KPI cards: (label, value, css class[, sub line[, extra card class]])."""
    out = []
    for c in cells:
        lbl, val, cls = c[0], c[1], c[2]
        sub = f"<div class='sub'>{c[3]}</div>" if len(c) > 3 and c[3] else ""
        card = c[4] if len(c) > 4 else ""
        out.append(f"<div class='td-kpi {card}'><div class='lbl'>{_html.escape(lbl)}</div>"
                   f"<div class='val {cls}'>{val}</div>{sub}</div>")
    st.markdown(f"<div class='td-kpis'>{''.join(out)}</div>", unsafe_allow_html=True)


def chips(items: list[tuple[str, str]]) -> str:
    """HTML for a row of status chips: (text, css class)."""
    return "<div class='td-chips'>" + "".join(f"<span class='td-chip {cls}'>{text}</span>" for text, cls in items) + "</div>"


def updown(v: float | None) -> str:
    if v is None or v != v:
        return ""
    return "up" if v > 0 else "dn" if v < 0 else ""
