"""Presentation layer: theme, CSS and small HTML components.

Keeping all styling here means ``app.py`` only contains page logic, and the
look & feel can be changed in one place without touching business code.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

# ------------------------------------------------------------------ design tokens
NAVY = "#0b1f33"
TEAL = "#0f766e"
TEAL_LIGHT = "#14b8a6"
GOLD = "#d4a24c"
INK = "#0f172a"
MUTED = "#64748b"
LINE = "#e2e8f0"
SURFACE = "#ffffff"
CANVAS = "#f5f7fb"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Playfair+Display:wght@600;700&display=swap');

html, body, [class*="css"] {{ font-family: 'Inter', system-ui, sans-serif; }}
.stApp {{ background: {CANVAS}; }}
.block-container {{ padding-top: 1.6rem; max-width: 1180px; }}
#MainMenu, footer {{ visibility: hidden; }}

/* ---- typography ---- */
h1, h2, h3 {{ color: {INK}; letter-spacing: -0.02em; }}
h2 {{ font-weight: 800; }}
h3 {{ font-weight: 700; }}

/* ---- sidebar ---- */
[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {LINE}; }}
.brand {{ display: flex; align-items: center; gap: 12px; padding: 4px 0 14px 0; }}
.brand-mark {{
  width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center; font-size: 22px;
  background: linear-gradient(135deg, {TEAL}, {TEAL_LIGHT}); box-shadow: 0 6px 16px rgba(15,118,110,.35);
}}
.brand-name {{ font-weight: 800; line-height: 1.1; color: {INK}; }}
.brand-tag {{ font-size: .72rem; color: {MUTED}; letter-spacing: .08em; text-transform: uppercase; }}

/* ---- buttons ---- */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{
  border-radius: 12px; font-weight: 600; border: 1px solid {LINE};
  transition: transform .12s ease, box-shadow .12s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  transform: translateY(-1px); box-shadow: 0 8px 18px rgba(15,23,42,.10); border-color: {TEAL};
}}
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {{
  background: linear-gradient(135deg, {TEAL}, {TEAL_LIGHT}); border: none; color: #fff;
  box-shadow: 0 8px 20px rgba(15,118,110,.30);
}}

/* ---- metric cards ---- */
[data-testid="stMetric"] {{
  background: {SURFACE}; border: 1px solid {LINE}; border-left: 4px solid {TEAL};
  border-radius: 14px; padding: 14px 18px; box-shadow: 0 4px 14px rgba(15,23,42,.05);
}}
[data-testid="stMetricLabel"] {{ color: {MUTED}; font-weight: 600; }}
[data-testid="stMetricValue"] {{ font-weight: 800; color: {INK}; }}

/* ---- forms, tables, expanders, alerts ---- */
[data-testid="stForm"] {{
  background: {SURFACE}; border: 1px solid {LINE}; border-radius: 16px; padding: 20px;
  box-shadow: 0 4px 14px rgba(15,23,42,.05);
}}
[data-testid="stExpander"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; }}
[data-testid="stDataFrame"] {{ border: 1px solid {LINE}; border-radius: 14px; overflow: hidden; }}
[data-testid="stAlert"] {{ border-radius: 14px; }}
hr {{ border-color: {LINE}; }}

/* ---- step tracker ---- */
.steps {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 1.4rem 0; }}
.step {{
  padding: 7px 16px; border-radius: 999px; font-size: .82rem; font-weight: 600;
  background: {SURFACE}; border: 1px solid {LINE}; color: {MUTED};
}}
.step.done {{ background: #e6f6f3; border-color: #99e0d4; color: {TEAL}; }}
.step.now  {{ background: {NAVY}; border-color: {NAVY}; color: #fff; box-shadow: 0 6px 16px rgba(11,31,51,.28); }}

/* ---- hero (text + photo, side by side) ---- */
.hero {{
  display: grid; grid-template-columns: 5fr 6fr; min-height: 360px; overflow: hidden;
  border-radius: 24px; background: linear-gradient(135deg, {NAVY} 0%, #12385a 100%);
  box-shadow: 0 24px 50px rgba(11,31,51,.28); margin-bottom: 1.6rem;
}}
.hero-text {{ padding: 44px 40px; display: flex; flex-direction: column; justify-content: center; color: #fff; }}
.hero-eyebrow {{ color: {GOLD}; font-weight: 700; font-size: .78rem; letter-spacing: .18em; text-transform: uppercase; }}
.hero-title {{
  font-family: 'Playfair Display', Georgia, serif; font-size: 2.7rem; line-height: 1.12;
  font-weight: 700; margin: 12px 0 14px 0; color: #fff;
}}
.hero-title em {{ color: {GOLD}; font-style: normal; }}
.hero-sub {{ color: #b7c7d9; font-size: 1rem; line-height: 1.6; max-width: 30rem; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px; }}
.chip {{
  padding: 6px 14px; border-radius: 999px; font-size: .78rem; font-weight: 600; color: #e8f1f8;
  background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.18);
}}
.hero-img {{
  background-size: cover; background-position: center; min-height: 360px;
  -webkit-mask-image: linear-gradient(to right, transparent 0, #000 12%);
          mask-image: linear-gradient(to right, transparent 0, #000 12%);
}}
@media (max-width: 820px) {{
  .hero {{ grid-template-columns: 1fr; }}
  .hero-img {{ min-height: 240px; -webkit-mask-image: none; mask-image: none; order: -1; }}
  .hero-text {{ padding: 28px 24px; }}
  .hero-title {{ font-size: 2rem; }}
}}
</style>
"""


def inject_css() -> None:
    """Apply the global theme. Call once, right after ``st.set_page_config``."""
    st.markdown(CSS, unsafe_allow_html=True)


def brand() -> None:
    """Logo block for the top of the sidebar."""
    st.sidebar.markdown(
        '<div class="brand"><div class="brand-mark">🧳</div><div>'
        '<div class="brand-name">Travel Expense<br>Manager</div>'
        '<div class="brand-tag">Track · Categorise · Predict</div></div></div>',
        unsafe_allow_html=True,
    )


@lru_cache(maxsize=4)
def _data_uri(path: str) -> str:
    """Embed an image as a data URI (cached, so it is read from disk once)."""
    file = Path(path)
    if not file.exists():
        return ""
    mime = "image/png" if file.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(file.read_bytes()).decode()}"


def hero(image_path: str, eyebrow: str, title_html: str, subtitle: str, chips: list[str]) -> None:
    """Split hero: headline on the left, photo on the right with a soft fade."""
    uri = _data_uri(image_path)
    image = f'<div class="hero-img" style="background-image:url(\'{uri}\')"></div>' if uri else "<div></div>"
    chip_html = "".join(f'<span class="chip">{c}</span>' for c in chips)
    st.markdown(
        f'<div class="hero"><div class="hero-text">'
        f'<div class="hero-eyebrow">{eyebrow}</div>'
        f'<div class="hero-title">{title_html}</div>'
        f'<div class="hero-sub">{subtitle}</div>'
        f'<div class="chips">{chip_html}</div></div>{image}</div>',
        unsafe_allow_html=True,
    )


def step_tracker(pages: list[str], current: str) -> None:
    """Pill row showing where you are in the guided flow (pages[0] is Home)."""
    pos = pages.index(current)
    pills = []
    for i, name in enumerate(pages[1:], start=1):
        state = "now" if i == pos else ("done" if i < pos else "")
        pills.append(f'<span class="step {state}">{name}</span>')
    st.markdown(f'<div class="steps">{"".join(pills)}</div>', unsafe_allow_html=True)
