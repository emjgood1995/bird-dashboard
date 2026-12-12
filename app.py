import json
import math
import random
import sqlite3
import datetime
import hashlib
import gzip
import html
import pathlib
import functools
import re
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import numpy as np
from zoneinfo import ZoneInfo
import pyarrow as pa

# pandas stores text with pyarrow, whose default memory pool keeps freed memory for
# reuse. The system allocator lets the malloc_trim call at the end of each run hand
# it back to the operating system, keeping the app under Streamlit Cloud's limit.
pa.set_memory_pool(pa.system_memory_pool())

st.set_page_config(layout="wide", page_title="Garden Bird Dashboard", page_icon="🐦")

# ---- Styling ----
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

  :root {
    --bg:     #F5F0E6;   /* warm paper */
    --panel:  #FFFDF8;   /* cream cards */
    --text:   #1E2A2B;   /* ink */
    --muted:  #5E6B6A;
    --border: #E6DECF;
    --shadow: none;
    --radius: 18px;
    --accent: #2E7D8C;   /* teal */
    --robin:  #D2603A;   /* highlight */
    --tint-teal:  #DCEDEF; --ink-teal:  #1F5A66;
    --tint-robin: #F8E3DA; --ink-robin: #9A3A1B;
    --tint-gold:  #F5E9CC; --ink-gold:  #6B5212;
  }

  .stApp {
    background: var(--bg);
    font-family: 'Plus Jakarta Sans', ui-sans-serif, system-ui, sans-serif !important;
    color: var(--text) !important;
    color-scheme: light !important;
  }
  /* Apply the theme font + force dark text on all text-bearing elements —
     NOT span (which breaks icon fonts like Material Symbols) */
  .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
  .stApp p, .stApp label, .stApp a, .stApp li,
  .stApp td, .stApp th,
  .stApp caption,
  .stApp input, .stApp textarea, .stApp select,
  .stApp .stRadio label {
    font-family: 'Plus Jakarta Sans', ui-sans-serif, system-ui, sans-serif !important;
    color: var(--text) !important;
  }
  /* Force dark text on spans and divs but preserve their font-family
     (so icon fonts like Material Symbols keep rendering as icons) */
  .stApp span, .stApp div {
    color: var(--text) !important;
  }
  /* Restore white for sidebar toggle button icons */
  [data-testid="stSidebarCollapseButton"] *,
  [data-testid="stSidebarNavExpandButton"] * {
    color: #ffffff !important;
    fill: #ffffff !important;
  }
  /* Muted text for captions and small helper text */
  .stApp .stCaption, .stApp [data-testid="stCaptionContainer"] span,
  .stApp small {
    color: var(--muted) !important;
  }
  /* Ensure markdown text inherits correctly */
  .stApp [data-testid="stMarkdownContainer"] p,
  .stApp [data-testid="stMarkdownContainer"] li,
  .stApp [data-testid="stMarkdownContainer"] span {
    color: var(--text) !important;
  }

  .block-container {
    padding-top: 3.25rem;   /* clears Streamlit's header strip so the brand bar isn't hidden */
    padding-bottom: 3rem;
    max-width: 1280px;
  }

  /* Sidebar */
  section[data-testid="stSidebar"] > div {
    background: #ECE4D4 !important;
    border-right: 1px solid var(--border) !important;
  }
  section[data-testid="stSidebar"] label,
  section[data-testid="stSidebar"] p,
  section[data-testid="stSidebar"] span {
    color: var(--muted) !important;
    font-size: 0.88rem;
    font-weight: 500;
  }

  /* Headings */
  h1 {
    color: var(--text) !important;
    letter-spacing: -0.02em;
    font-weight: 800 !important;
  }
  h2, h3 {
    color: var(--text) !important;
    letter-spacing: -0.01em;
    font-weight: 800 !important;
  }

  /* Sidebar navigation radio buttons */
  section[data-testid="stSidebar"] .stRadio > div {
    gap: 2px !important;
  }
  section[data-testid="stSidebar"] .stRadio label {
    padding: 8px 12px !important;
    border-radius: 10px !important;
    cursor: pointer !important;
    transition: background 0.15s ease !important;
  }
  section[data-testid="stSidebar"] .stRadio label:hover {
    background: rgba(46,125,140,0.08) !important;
  }
  section[data-testid="stSidebar"] .stRadio label[data-checked="true"],
  section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:has(input:checked) {
    background: rgba(46,125,140,0.12) !important;
    color: var(--accent) !important;
    font-weight: 600 !important;
  }

  /* KPI metric cards */
  div[data-testid="stMetric"] {
    background: var(--panel) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 18px 20px !important;
    box-shadow: none !important;
    height: 100% !important;
    min-height: 132px !important;
    box-sizing: border-box !important;
  }
  /* Cards in one row share the tallest card's height, so they always line up. */
  [data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) { align-items: stretch !important; }
  [data-testid="stColumn"]:has(div[data-testid="stMetric"]) > div,
  [data-testid="stColumn"]:has(div[data-testid="stMetric"]) [data-testid="stVerticalBlock"],
  [data-testid="stColumn"] [data-testid="stElementContainer"]:has(> div[data-testid="stMetric"]),
  [data-testid="stColumn"] [data-testid="stElementContainer"]:has(div[data-testid="stMetric"]) { height: 100% !important; }
  div[data-testid="stMetric"] label {
    color: var(--muted) !important;
    font-weight: 700 !important;
    font-size: 0.9rem !important;
    text-transform: none;
    letter-spacing: 0;
  }
  div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    color: var(--text) !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em;
    font-size: 2.1rem !important;
  }
  /* Icon chips: a tinted square behind each card's line icon (column order sets the tint). */
  div[data-testid="stMetric"] [data-testid="stMetricIcon"] {
    background: var(--tint-teal) !important; color: var(--ink-teal) !important;
    border-radius: 10px !important; padding: 7px !important; font-size: 1.15rem !important;
    margin-right: 4px !important;
  }
  [data-testid="stColumn"]:nth-child(1) div[data-testid="stMetric"] [data-testid="stMetricIcon"] {
    background: var(--tint-robin) !important; color: var(--ink-robin) !important; }
  [data-testid="stColumn"]:nth-child(3) div[data-testid="stMetric"] [data-testid="stMetricIcon"] {
    background: var(--tint-gold) !important; color: var(--ink-gold) !important; }
  /* Deltas as soft pills */
  div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    border-radius: 999px !important; padding: 2px 10px !important; font-weight: 700 !important;
  }

  /* Inputs */
  div[data-baseweb="select"] * ,
  div[data-baseweb="input"] * ,
  div[data-baseweb="textarea"] * {
    color: var(--text) !important;
  }
  div[data-baseweb="select"] > div,
  div[data-baseweb="input"] > div,
  div[data-baseweb="textarea"] > div {
    background: #ffffff !important;
    border-radius: 10px !important;
    border-color: var(--border) !important;
  }
  /* Option buttons in the main area: radios styled as pills.
     Streamlit 1.67 structure: [stRadioGroup] > div[data-selected] (one per
     option) > label[stRadioOption] > span(input) + div > (circle div,
     markdown); an optional [stRadioCaption] follows the label. */
  [data-testid="stMain"] [data-testid="stRadioGroup"] {
    gap: 8px !important;
    flex-wrap: wrap !important;
  }
  [data-testid="stMain"] [data-testid="stRadioGroup"] > div {
    background: #ffffff !important;
    border: 1px solid rgba(30,42,43,0.14) !important;
    border-radius: 999px !important;
    box-shadow: 0 2px 8px rgba(30,42,43,0.04) !important;
    padding: 7px 13px !important;
    margin: 0 !important;
    cursor: pointer !important;
    position: relative !important;
  }
  /* Stretch each option's clickable label over its whole pill/tab, so clicking
     the padding or the description (which sits outside the label) selects it. */
  [data-testid="stMain"] [data-testid="stRadioOption"]::after {
    content: "" !important;
    position: absolute !important;
    inset: 0 !important;
    z-index: 1 !important;
  }
  [data-testid="stMain"] [data-testid="stRadioCaption"] {
    pointer-events: none !important;
  }
  [data-testid="stMain"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {
    display: none !important;
  }
  [data-testid="stMain"] [data-testid="stRadioGroup"] > div[data-selected="true"] {
    background: rgba(46,125,140,0.13) !important;
    border-color: rgba(46,125,140,0.55) !important;
  }
  [data-testid="stMain"] [data-testid="stRadioOption"] p {
    font-size: 0.95rem !important;
    font-weight: 700 !important;
    line-height: 1.2 !important;
  }

  /* Page view switchers (page_tabs helper): styled as a full-width tab bar */
  /* The invisible scroll-to-top script frame shouldn't take up any space. */
  [class*="st-key-scrolltop_"], [data-testid="stLayoutWrapper"]:has(> [class*="st-key-scrolltop_"]) { display: none !important; }
  /* Species names in text link to their profile: same colour as the text, dotted underline. */
  .stApp a.sp-link, .stApp a.sp-link:visited {
    color: inherit !important;
    text-decoration: underline dotted rgba(46, 125, 140, 0.7) !important;
    text-underline-offset: 3px;
  }
  .stApp a.sp-link:hover { color: var(--accent) !important; text-decoration-style: solid !important; }
  .stApp [data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"] p,
  .stApp [data-testid="stBaseButton-primary"] p, .stApp [data-testid="stBaseButton-primary"] span {
    color: #FFFDF8 !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] {
    display: grid !important;
    grid-auto-flow: column !important;
    grid-auto-columns: minmax(0, 1fr) !important;
    gap: 0 !important;
    border-bottom: 2px solid rgba(30,42,43,0.14) !important;
    margin-bottom: 1.25rem !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] > div {
    background: transparent !important;
    border: none !important;
    border-bottom: 4px solid transparent !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    padding: 12px 16px !important;
    margin: 0 0 -2px 0 !important;
    transition: background 0.15s ease, border-color 0.15s ease !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] > div:hover {
    background: rgba(46,125,140,0.06) !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] > div[data-selected="true"] {
    background: rgba(46,125,140,0.10) !important;
    border-bottom-color: var(--accent, #2E7D8C) !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioOption"] p {
    font-size: 1.12rem !important;
    font-weight: 800 !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioCaption"] p {
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    color: var(--muted, #5E6B6A) !important;
    margin-top: 2px !important;
  }
  [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] > div:not([data-selected="true"]) p {
    opacity: 0.78 !important;
  }
  @media (max-width: 700px) {
    [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioGroup"] > div {
      padding: 10px 8px !important;
    }
    [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioOption"] p {
      font-size: 0.98rem !important;
    }
    [data-testid="stMain"] [class*="st-key-pagetabs_"] [data-testid="stRadioCaption"] {
      display: none !important;
    }
  }

  /* Charts: one cream card each (the figure itself is transparent), no hover toolbar */
  .js-plotly-plot .plotly .modebar-container { display: none !important; }
  /* No padding here: Plotly draws at the element's full width, so padding pushed the right edge
     (legends, last tick) and bottom outside the card. Breathing room comes from chart margins. */
  [data-testid="stPlotlyChart"] {
    background: var(--panel) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 0 !important;
    overflow: hidden !important;
  }
  [class*="st-key-newscard_"] [data-testid="stPlotlyChart"] {
    background: transparent !important; border: none !important; padding: 0 !important;
  }
  /* Brand bar and date header */
  .brand-bar { display: flex; align-items: center; gap: 12px; margin: 0 0 4px 0; }
  .brand-chip { width: 44px; height: 44px; border-radius: 14px; background: var(--tint-robin);
    display: grid; place-items: center; flex: 0 0 auto; }
  .brand-name { font-weight: 800 !important; font-size: 1.15rem !important; color: var(--text) !important; }
  .brand-tag { font-size: 0.9rem !important; color: var(--muted) !important; }
  .date-kicker { font-size: 0.95rem !important; font-weight: 700 !important; color: #8A6A3E !important; }

  hr { border-color: var(--border) !important; margin: 1rem 0 !important; }

  /* Header: transparent so it takes no visual space but keeps sidebar toggle in the DOM */
  header[data-testid="stHeader"] {
    background: var(--bg) !important;
    box-shadow: none !important;
  }
  /* Hide only the menu button inside the toolbar — NOT the toolbar container itself,
     which breaks the header flexbox layout and makes the expand button disappear */
  [data-testid="stMainMenu"] { display: none !important; }
  .stDecoration { display: none !important; }

  /* Birthday banner animation */
  @keyframes birthday-shimmer {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
  }
  .birthday-banner {
    font-size: 3rem;
    font-weight: 800;
    letter-spacing: 0.25em;
    text-align: center;
    background: linear-gradient(
      270deg, #2E7D8C, #b89040, #8c5a70, #4a7090, #d4ac60, #5c8c5c, #c47a5a
    );
    background-size: 400% 400%;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    animation: birthday-shimmer 4s ease infinite;
    padding: 1rem 0 0.5rem 0;
    margin-bottom: 0;
  }

  /* Garden news feed */
  .news-feed-title {
    color: var(--text) !important;
    font-size: 2.25rem !important;
    font-weight: 800 !important;
    letter-spacing: 0 !important;
    line-height: 1.1 !important;
    margin: 0 0 18px 0 !important;
  }
  .daily-date-panel {
    padding: 2px 0 !important;
    margin: 0 0 10px 0 !important;
  }
  .daily-date-title {
    color: var(--text) !important;
    font-size: 2.3rem !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em !important;
    line-height: 1.1 !important;
  }
  .weather-strip {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 8px 22px !important;
    color: var(--muted) !important;
    font-size: 0.98rem !important;
    padding: 4px 2px 14px 2px !important;
  }
  .daily-controls-spacer {
    height: 4px !important;
  }
  [class*="st-key-newscard_"] {
    background: var(--panel) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    box-shadow: none !important;
    padding: 16px 18px 14px 18px !important;
    margin: 0 0 12px 0 !important;
    gap: 0.4rem !important;
  }
  .news-cat { display: inline-flex; align-items: center; gap: 8px; font-size: 0.75rem !important;
    font-weight: 800 !important; letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 4px; }
  .news-chip { width: 30px; height: 30px; border-radius: 9px; background: var(--panel);
    display: inline-grid; place-items: center; }
  /* Streamlit pulls text blocks up 16px to offset paragraph margins; the card text
     isn't in paragraphs, so undo that or the last line spills out of the card. */
  [class*="st-key-newscard_"] [data-testid="stMarkdownContainer"],
  [class*="st-key-newscard_"] [data-testid="stCaptionContainer"] {
    margin-bottom: 0 !important;
  }
  [class*="st-key-newscard_"] [data-testid="stCaptionContainer"] p {
    margin-bottom: 0 !important;
  }
  .news-stat {
    font-size: 1.9rem !important;
    font-weight: 800 !important;
    line-height: 1.05 !important;
    margin-bottom: 4px !important;
    font-variant-numeric: tabular-nums !important;
  }
  .news-headline {
    color: var(--text) !important;
    font-size: 1.06rem !important;
    font-weight: 800 !important;
    line-height: 1.3 !important;
  }
  .news-detail {
    color: var(--muted) !important;
    font-size: 0.98rem !important;
    font-weight: 500 !important;
    line-height: 1.35 !important;
  }
  @media (max-width: 700px) {
    .news-feed-title {
      font-size: 1.85rem !important;
      margin-bottom: 12px !important;
    }
    .daily-date-title {
      font-size: 1.45rem !important;
    }
    .news-headline {
      font-size: 1.08rem !important;
    }
  }

  /* ── Sidebar toggle buttons — visual only, don't touch font/icons ──── */
  [data-testid="stSidebarCollapseButton"],
  [data-testid="stSidebarNavExpandButton"] {
    visibility: visible !important;
    opacity: 1 !important;
    background: var(--accent) !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 8px !important;
    box-shadow: 0 2px 8px rgba(30,42,43,0.22) !important;
  }
  /* Force icon colour to white so it reads clearly against the green */
  [data-testid="stSidebarCollapseButton"] span,
  [data-testid="stSidebarCollapseButton"] svg {
    color: #ffffff !important;
    fill: #ffffff !important;
  }
  [data-testid="stSidebarCollapseButton"]:hover,
  [data-testid="stSidebarNavExpandButton"]:hover,
  .stApp [data-testid="stExpandSidebarButton"]:hover {
    background: #1F5A66 !important;
  }
  /* Sidebar open/close arrows: white on teal. Needs the extra specificity to beat the
     sidebar's muted-text rule, which otherwise paints the arrows grey on teal. */
  .stApp section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] span,
  .stApp section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
  .stApp [data-testid="stExpandSidebarButton"] span,
  .stApp [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {
    color: #FFFDF8 !important;
  }
  .stApp [data-testid="stExpandSidebarButton"] {
    background: var(--accent) !important;
    border: none !important;
    border-radius: 8px !important;
  }
</style>
""", unsafe_allow_html=True)


# ---- Colour system ----
# A cohesive British-garden palette: foliage greens, earth tones, sky blues,
# harvest golds, mossy olives, hedgerow berries. Nothing electric or garish.
NATURE_PALETTE = [
    "#2E7D8C",  # teal (theme accent)
    "#4a7090",  # lake blue
    "#b89040",  # harvest gold
    "#7a5c3d",  # dark bark
    "#6b7c4a",  # olive moss
    "#8c5a70",  # bramble berry
    "#5c8c5c",  # leaf green
    "#6a90b0",  # sky blue
    "#d4ac60",  # warm amber
    "#a07850",  # warm earth
    "#8c9c60",  # lichen
    "#4a5c70",  # dusk blue
    "#c47a5a",  # autumn terracotta
    "#7aaa6a",  # fresh growth
    "#8ab4c8",  # pale sky
    "#c4a07a",  # sandy loam
    "#a3c47a",  # spring sage
    "#607080",  # slate
    "#8c6b8c",  # heather
    "#90a890",  # soft sage
]

# Meaningful colours for UK conservation status
STATUS_COLORS = {
    "Green":            "#5c8c5c",
    "Amber":            "#d4ac60",
    "Red":              "#c47a5a",
    "Review Recording": "#8c9c8c",
    "Introduced":       "#4a7090",
    "Migrant":          "#6a90b0",
    "Scarce Migrant":   "#8ab4c8",
}

NEWS_CATEGORY_COLORS = {
    "Record": "#2E7D8C",
    "Activity": "#b89040",
    "Arrival": "#6a90b0",
    "Seasonal timing": "#7aaa6a",
    "Species": "#6b7c4a",
    "Garden year": "#8c5a70",
    "Dawn chorus": "#c47a5a",
    "Comeback": "#4a7090",
    "Absence": "#607080",
    "Community mix": "#5c8c5c",
    "Time of day": "#d4ac60",
    "Weather": "#4a7090",
    "Data quality": "#8c6b8c",
    "Diversity": "#7aaa6a",
}

# UK conservation status (BoCC5). Red/amber/green are the lists' own names; the green is
# shifted towards teal so red and green stay distinct for colour-blind readers (validated).
CONSERVATION_COLORS = {
    "Red": "#d03b3b", "Amber": "#e8a317", "Green": "#1f8a7a",
    "Former breeder": "#7b68b5", "Not assessed": "#c4c3ba",
}

# Diet follows AVONET's trophic niches (Tobias et al. 2022); colours are the dataviz
# skill's validated categorical palette, in fixed order (colour-blind safe as a set).
DIET_COLORS = {
    "Invertivore":      "#2a78d6",
    "Omnivore":         "#eb6834",
    "Aquatic predator": "#1baf7a",
    "Granivore":        "#eda100",
    "Vertivore":        "#e87ba4",
    "Herbivore":        "#008300",
    "Frugivore":        "#6250d6",
    "Nectarivore":      "#e34948",
    "Scavenger":        "#a3a196",
    "Unclassified":     "#8c9c8c",
}

PRIMARY   = "#2E7D8C"  # teal: main single-series colour (Field Journal theme)
SECONDARY = "#4a7090"  # lake blue
TERTIARY  = "#C8962E"  # gold

# Green-to-forest colorscale for heatmap
HEATMAP_SCALE = [   # paper to deep teal
    [0.00, "#F5F0E6"],
    [0.20, "#CFE3E4"],
    [0.50, "#7FB3B9"],
    [0.75, "#3F8F99"],
    [1.00, "#1F5A66"],
]

MONTH_LABELS = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Aug",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}

TIME_BUCKET_COLORS = {
    "Dawn (5–8)":       "#d4ac60",
    "Morning (8–12)":   "#5c8c5c",
    "Afternoon (12–17)":"#b89040",
    "Dusk (17–20)":     "#8c5a70",
    "Night (20–5)":     "#4a5c70",
}

SEASON_COLORS = {
    "Spring": "#7aaa6a",
    "Summer": "#d4ac60",
    "Autumn": "#c47a5a",
    "Winter": "#4a7090",
}


# One fixed colour per UK status, so a status looks the same on every chart (colour follows the
# category, never its order). Main statuses use the validated categorical palette in its fixed
# order; "Other" and admin categories are neutral greys.
UK_STATUS_ORDER = ["Resident", "Summer visitor", "Winter visitor", "Introduced species", "Passage migrant",
                   "Scarce visitor", "Rare vagrant", "Reintroduced", "Extinct", "Other",
                   "Review Recording", "False Positive"]
UK_STATUS_COLORS = {
    "Resident": "#2a78d6", "Summer visitor": "#eb6834", "Winter visitor": "#1baf7a",
    "Introduced species": "#9b2d6e",  # plum: clears colour-blind checks against the three above
    # Rare in a garden; kept distinct, but they'll seldom share a chart with each other.
    "Passage migrant": "#eda100", "Scarce visitor": "#e87ba4", "Rare vagrant": "#5a3d1e",
    "Reintroduced": "#3d3a8c",
    "Extinct": "#7d7b72", "Other": "#a3a196", "Review Recording": "#c4c3ba", "False Positive": "#c4c3ba",
}


def status_color_map(statuses):
    """Colour map for UK statuses: the same fixed colour for a status on every chart."""
    return {s: UK_STATUS_COLORS.get(s, "#a3a196") for s in statuses}


def _hex_to_rgb(hex_color: str) -> str:
    """Convert '#rrggbb' to 'r, g, b' string for use in rgba()."""
    h = hex_color.lstrip("#")
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"


# Chart text uses the device's own system font: Plotly sizes legends and margins from the font
# it measures when it first draws, and a web font still downloading then gets clipped later.
CHART_FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def style_fig(fig):
    """House style for every chart: transparent on its cream card, one font, one legend style."""
    if fig.layout.title.text:
        fig.update_layout(title=dict(font=dict(size=17, color="#1E2A2B"), x=0.01, xanchor="left"))
    legend = dict(
        font=dict(size=12, color="#1E2A2B"),
        title=dict(font=dict(size=12, color="#5E6B6A")),
        bgcolor="rgba(0,0,0,0)",
        borderwidth=0,
    )
    # Charts that didn't place their legend get the house position: one horizontal row above
    # the plot, left-aligned (it wraps onto more rows rather than squeezing the chart).
    lg = fig.layout.legend
    if lg.orientation is None and lg.y is None and lg.x is None:
        if fig.layout.title.text:
            # A chart with its own title: legend along the bottom so it can't sit over the title.
            legend.update(orientation="h", yref="container", yanchor="bottom", y=0.01, xanchor="left", x=0.01)
        else:
            legend.update(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
    # Keep margins a chart set for itself (e.g. room for a legend below it); fill in the rest.
    m = fig.layout.margin
    margin = dict(l=18 if m.l is None else m.l, r=22 if m.r is None else m.r,
                  t=58 if m.t is None else m.t, b=16 if m.b is None else m.b)
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",   # the chart's cream card shows through
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=CHART_FONT, color="#1E2A2B", size=13),
        legend=legend,
        margin=margin,
        hoverlabel=dict(
            bgcolor="#FFFDF8",
            bordercolor="rgba(30,42,43,0.15)",
            font=dict(family=CHART_FONT, size=13, color="#1E2A2B"),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="rgba(30,42,43,0.06)",
        zeroline=False,
        linecolor="rgba(30,42,43,0.10)",
        title_font=dict(size=13, color="#5E6B6A"),
        tickfont=dict(size=12, color="#5E6B6A"),
        automargin=True,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(30,42,43,0.06)",
        zeroline=False,
        linecolor="rgba(30,42,43,0.10)",
        title_font=dict(size=13, color="#5E6B6A"),
        tickfont=dict(size=12, color="#5E6B6A"),
        automargin=True,
    )
    return fig


def assign_time_bucket(hour):
    if 5 <= hour < 8:
        return "Dawn (5–8)"
    elif 8 <= hour < 12:
        return "Morning (8–12)"
    elif 12 <= hour < 17:
        return "Afternoon (12–17)"
    elif 17 <= hour < 20:
        return "Dusk (17–20)"
    else:
        return "Night (20–5)"


@st.cache_data
def compute_nmds(feature_matrix, species_list):
    # Imported here, not at the top: scikit-learn alone adds ~70 MB to every page.
    from scipy.spatial.distance import pdist, squareform
    from sklearn.manifold import MDS

    dist = squareform(pdist(feature_matrix, metric="braycurtis"))
    mds = MDS(
        n_components=2,
        metric=False,
        dissimilarity="precomputed",
        n_init=10,
        max_iter=500,
        random_state=42,
    )
    coords = mds.fit_transform(dist)
    stress = mds.stress_
    return coords, stress


@st.cache_data(ttl=86400)
def fetch_wiki_summary(title: str):
    """Fetch a Wikipedia summary for the given page title."""
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
    headers = {"User-Agent": "GardenBirdDashboard/1.0 (https://github.com/emjgood1995/bird-dashboard)"}
    try:
        resp = requests.get(url, headers=headers, timeout=(3, 6))
        if resp.status_code != 200:
            return None
        data = resp.json()
        return {
            "extract": data.get("extract", ""),
            "thumbnail_url": data.get("thumbnail", {}).get("source"),
            "page_url": data.get("content_urls", {}).get("desktop", {}).get("page", ""),
            "title": data.get("title", title),
        }
    except Exception:
        return None


REFERENCE_KINDS = ["Song", "Call", "Alarm", "Flight call", "Song & calls", "Recording"]


def _reference_kind(text, com_name):
    """Label a recording from its title and description: Song, Call, Alarm, Flight call…"""
    t = text.lower()
    if com_name:
        t = t.replace(com_name.lower(), " ")  # "Song Thrush" shouldn't make everything a song
    song = re.search(r"\bsong\b|\bsinging\b|\bsings?\b", t)
    call = re.search(r"\bcalls?\b", t)
    if "alarm" in t:
        return "Alarm"
    if "flight call" in t:
        return "Flight call"
    if song and call:
        return "Song & calls"
    if call:
        return "Call"
    if song:
        return "Song"
    return "Recording"


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_bird_audios(sci_name: str, com_name: str = "", limit: int = 6):
    """Up to `limit` reference recordings of a species from Wikimedia Commons.

    Birds have several quite different calls, so this returns a variety: one of each
    kind found (song, call, alarm, flight call) first, then more in search order.
    Each item: file, format, page, title, kind, credit, licence. [] if none or on error.
    """
    api = "https://commons.wikimedia.org/w/api.php"
    try:
        resp = requests.get(api, headers=WIKI_HEADERS, timeout=(3, 8), params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
            "gsrlimit": 30, "gsrsearch": f'"{sci_name}" filetype:audio',
            "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
            "iiextmetadatafilter": "ImageDescription|Artist|LicenseShortName",
        })
        resp.raise_for_status()
        pages = sorted(resp.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    except Exception:
        return []

    def plain(value):
        return re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(value or ""))).strip()

    found = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        title = page.get("title", "").removeprefix("File:")
        desc = plain(meta.get("ImageDescription", {}).get("value"))
        # Only recordings of this species: named in the title (xeno-canto copies and most
        # others), or an iNaturalist "Observation sound of … (Latin name)".
        about_it = (sci_name.lower() in title.lower()
                    or (desc.startswith("Observation sound of") and f"({sci_name.lower()})" in desc.lower()))
        if not about_it or not info.get("url") or info.get("size", 0) > SPEC_MAX_BYTES:
            continue
        mime = info.get("mime", "")
        found.append({
            "file": info["url"], "page": info.get("descriptionurl", ""), "title": title,
            "format": "audio/ogg" if "ogg" in mime else ("audio/wav" if "wav" in mime else "audio/mpeg"),
            "kind": _reference_kind(f"{title} {desc}", com_name),
            "credit": plain(meta.get("Artist", {}).get("value"))[:60],
            "licence": plain(meta.get("LicenseShortName", {}).get("value")),
        })
    # One of each kind first, then the rest in search order.
    chosen, seen = [], set()
    for item in found:
        if item["kind"] not in seen:
            chosen.append(item)
            seen.add(item["kind"])
    chosen += [item for item in found if item not in chosen]
    chosen = chosen[:limit]
    return sorted(chosen, key=lambda r: REFERENCE_KINDS.index(r["kind"]))


def xeno_canto_key():
    """The app's xeno-canto API key from secrets ([xeno_canto] key = "..."), or None."""
    try:
        return st.secrets.get("xeno_canto", {}).get("key") or None
    except Exception:
        return None


XC_QUALITY_RANK = {"A": 0, "B": 1}


def _licence_label(url):
    """'https://creativecommons.org/licenses/by-nc-sa/4.0/' -> 'CC BY-NC-SA 4.0'."""
    m = re.search(r"licenses/([a-z-]+)/([\d.]+)", url or "")
    return f"CC {m.group(1).upper()} {m.group(2)}" if m else ""


def _xc_search(query, key):
    r = requests.get("https://xeno-canto.org/api/3/recordings", headers=WIKI_HEADERS, timeout=(3, 10),
                     params={"query": query, "key": key, "per_page": 100})
    r.raise_for_status()
    return r.json().get("recordings", [])


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_xc_audios(sci_name: str, com_name: str = "", per_kind: int = 10, _key: str = ""):
    """Reference recordings of a species from xeno-canto, up to `per_kind` of each sound type,
    in the same form as fetch_bird_audios. UK recordings first (quality A or B, under two
    minutes), topped up from the rest of Europe if the UK has few. [] if none; raises on a
    network or API error, so failures aren't cached. The key is left out of the cache key.

    The sound type ("song", "call", "alarm call", "flight call") is the recordist's own label.
    Only the species name and the app's key are sent.
    """
    def search(name):
        base = f'sp:"{name.lower()}" q:">C" len:"<120"'
        found = _xc_search(f'{base} cnt:"united kingdom"', _key)
        if len(found) < 2 * per_kind:
            found += _xc_search(f"{base} area:europe", _key)
        return found

    recs = search(sci_name)
    if not recs:
        # BirdNET follows eBird's taxonomy and xeno-canto the IOC's, so a few species are filed
        # under different Latin names (Corvus vs Coloeus monedula). Retry with GBIF's accepted name.
        accepted = gbif_accepted_name(sci_name)
        if accepted and accepted.lower() != sci_name.lower():
            recs = search(accepted)
    found, seen_ids = [], set()
    for r in recs:
        if r.get("id") in seen_ids or r.get("status", "identified") != "identified" or not r.get("file"):
            continue
        seen_ids.add(r.get("id"))
        cnt = r.get("cnt", "")
        place = ", ".join(x for x in (r.get("loc", "").split(",")[0].strip(),
                                       "" if cnt.lower() == "united kingdom" else cnt) if x)
        found.append({
            "file": r["file"], "page": r.get("url", ""), "title": f"XC{r.get('id')}",
            "format": {"wav": "audio/wav", "ogg": "audio/ogg", "flac": "audio/flac"}.get(
                (r.get("file-name") or "").rsplit(".", 1)[-1].lower(), "audio/mpeg"),
            "kind": _reference_kind(r.get("type", ""), ""),
            "credit": (r.get("rec") or "")[:60], "licence": _licence_label(r.get("lic")),
            "source": "xeno-canto", "place": r.get("cnt", ""),
            "label": " · ".join(x for x in (place, r.get("q", ""), r.get("length", ""),
                                            (r.get("rec") or "")[:30]) if x),
            # Cleaner first: UK, best quality, no other species named in the background.
            "_rank": (r.get("cnt", "").lower() != "united kingdom", XC_QUALITY_RANK.get(r.get("q"), 2),
                      len(r.get("also") or [])),
        })
    found.sort(key=lambda x: x["_rank"])
    chosen, per = [], {}
    for item in found:
        if per.get(item["kind"], 0) < per_kind:
            per[item["kind"]] = per.get(item["kind"], 0) + 1
            chosen.append({k: v for k, v in item.items() if k != "_rank"})
    return sorted(chosen, key=lambda r: REFERENCE_KINDS.index(r["kind"]))  # stable: best first within a kind


def reference_recordings(sci_name, com_name):
    """xeno-canto recordings when the app has a key and finds some; otherwise Wikimedia Commons."""
    key = xeno_canto_key()
    refs = []
    if key:
        try:
            refs = fetch_xc_audios(sci_name, com_name, _key=key)
        except Exception:
            refs = []
    return refs or fetch_bird_audios(sci_name, com_name, limit=30)


def choose_reference(sci_name, com_name, key, side=False):
    """Picker for a species' reference recordings (shown only if there's a choice).

    Place it in a row above the garden/reference columns so both players stay level, or with
    side=True in a narrow column beside them.
    Returns the chosen recording, or None if Commons has none.
    """
    refs = reference_recordings(sci_name, com_name)
    if not refs:
        return None
    kinds = list(dict.fromkeys(r["kind"] for r in refs))  # already in REFERENCE_KINDS order
    kind = kinds[0]
    if len(kinds) > 1:
        kind_args = dict(
            format_func=lambda k: "Other" if k == "Recording" else k,
            help="Birds have several quite different sounds, so compare like with like. Types are the "
                 "recordist's own (xeno-canto) or come from the file's description (Wikimedia Commons).",
        )
        if side:  # narrow column beside the spectrograms: a vertical list fits without scrolling
            kind = st.radio("Reference: type of sound", kinds, key=f"{key}_{sci_name}_kind", **kind_args)
        else:
            kind = st.segmented_control("Reference: type of sound", kinds, default=kinds[0],
                                        key=f"{key}_{sci_name}_kind", **kind_args) or kinds[0]
    options = [r for r in refs if r["kind"] == kind][:10]
    if len(options) == 1:
        return options[0]
    pick = st.selectbox(
        "Recording", range(len(options)), key=f"{key}_{sci_name}_{kind}",
        format_func=lambda i: f"{i + 1}. " + (options[i].get("label")
                                               or " · ".join(x for x in (options[i]["title"][:45],
                                                                         options[i]["credit"][:30]) if x)),
        help="Place · xeno-canto quality grade (A best) · length · recordist. Best first: UK recordings "
             "(country shown only if elsewhere), then A before B, then fewest other species in the background.",
    )
    return options[pick or 0]


def show_reference(ref, com_name, key, link=False):
    """A reference recording with its spectrogram and credit (the column beside a garden clip).

    link: make the species name open its profile in a new tab (used on Calibrate)."""
    name = link_species_html(com_name, new_tab=True) if link else html.escape(com_name)
    st.caption(f"Reference {name}" + (f" · {html.escape(ref['kind'].lower())}" if ref else ""),
               unsafe_allow_html=True)
    if not ref:
        st.caption("No reference recording found on xeno-canto or Wikimedia Commons.")
        return
    st.audio(ref["file"], format=ref["format"])
    spec = reference_spectrogram(ref["file"])
    if spec is not None:
        show_spectrogram(spec, key=f"spec_{key}_{ref['title']}")
    credit = " · ".join(x for x in (ref["credit"], ref["licence"]) if x)
    source = ref.get("source", "Wikimedia Commons")
    where = f" · {ref['title']}" + (f", {ref['place']}" if ref.get("place") else "") if source == "xeno-canto" else ""
    st.caption(f"[{source}]({ref['page']}){where}" + (f" · {credit}" if credit else "")
               + (f" · first {SPEC_MAX_SECONDS} seconds shown" if spec is not None else ""))


# ---- Load data ----
APP_DIR = pathlib.Path(__file__).resolve().parent
REMOTE_DB_PATH = APP_DIR / "birds.db"          # downloaded copy (git-ignored)
LEGACY_DB_PATH = APP_DIR / "birds_lfs.db"      # old git/LFS copy, local dev only


def r2_settings():
    """Return the [r2] secrets block, or None when R2 isn't configured."""
    try:
        cfg = dict(st.secrets["r2"])
    except Exception:
        return None
    required = ("account_id", "access_key_id", "secret_access_key", "bucket")
    if not all(cfg.get(k) for k in required):
        return None
    cfg.setdefault("object_key", "birds.db.gz")
    return cfg


@st.cache_data(ttl=3600, show_spinner="Fetching latest bird data…")
def sync_remote_database(account_id, access_key_id, secret_access_key, bucket, object_key):
    """Download the database from Cloudflare R2 if it changed since last check.

    Runs at most once an hour (cache TTL). Compares the object's ETag with
    the last downloaded one so unchanged data is never re-downloaded.
    Returns the ETag of the copy now on disk.
    """
    import gzip
    import os
    import shutil
    import tempfile

    import boto3

    # Its own client: this runs at start-up, before the shared r2_client() further
    # down the file is defined (and it only runs once an hour, so memory is fine).
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        region_name="auto",
    )
    etag_path = REMOTE_DB_PATH.with_suffix(".etag")
    remote_etag = s3.head_object(Bucket=bucket, Key=object_key)["ETag"]
    if REMOTE_DB_PATH.exists() and etag_path.exists() and etag_path.read_text() == remote_etag:
        return remote_etag

    fd, tmp_name = tempfile.mkstemp(dir=APP_DIR, suffix=".db.tmp")
    try:
        with os.fdopen(fd, "wb") as out:
            body = s3.get_object(Bucket=bucket, Key=object_key)["Body"]
            if object_key.endswith(".gz"):
                with gzip.GzipFile(fileobj=body) as src:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
            else:
                shutil.copyfileobj(body, out, length=1024 * 1024)
        os.replace(tmp_name, REMOTE_DB_PATH)  # atomic swap; open readers keep old file
    except BaseException:
        pathlib.Path(tmp_name).unlink(missing_ok=True)
        raise
    etag_path.write_text(remote_etag)
    return remote_etag


def resolve_database_path():
    cfg = r2_settings()
    if cfg is None:
        if LEGACY_DB_PATH.exists():
            return LEGACY_DB_PATH
        st.error(
            "No bird database found. Add an `[r2]` section to the Streamlit "
            "secrets so the app can download it from Cloudflare R2."
        )
        st.stop()
    try:
        sync_remote_database(**cfg)
    except Exception as exc:
        if REMOTE_DB_PATH.exists():
            st.warning(f"Couldn't check for new bird data ({exc}); showing the last downloaded copy.")
        else:
            st.error(f"Couldn't download the bird database from R2: {exc}")
            st.stop()
    return REMOTE_DB_PATH


DB_PATH = resolve_database_path()
STATUS_PATH = APP_DIR / "UK_Birds_Generalized_Status.xlsx"
DIET_PATH = APP_DIR / "species_diet.json"
# UK conservation status, Birds of Conservation Concern 5 (Stanbury et al. 2021), built
# from the published per-species table by scripts/validate_species_tables.py.
CONSERVATION_PATH = APP_DIR / "species_conservation.json"
CONSERVATION_ORDER = ["Red", "Amber", "Green", "Former breeder", "Not assessed"]
# Plain-English meanings, from the BoCC5 summary (BTO/RSPB/JNCC). The review scores each
# species on historical decline, recent population and range trends, population size,
# localisation, international importance, and global and European threat status.
CONSERVATION_DEFINITIONS = {
    "Red": "Highest conservation concern. Mostly species whose UK numbers or range have roughly "
           "halved in recent decades; also severe historical declines that haven't recovered, "
           "and species threatened globally.",
    "Amber": "Moderate concern: for example a moderate decline, recovery from an earlier decline, "
             "a rare or very localised UK population, a large share of the European population "
             "living here, or concern at European level.",
    "Green": "Assessed and not meeting any Red or Amber criterion: the lowest level of concern.",
    "Former breeder": "Used to breed regularly in the UK but no longer does (for example Golden "
                      "Oriole, Wryneck), so isn't placed on a list.",
    "Not assessed": "Not part of the review: mainly rare vagrants and introduced species, which "
                    "don't breed or winter here regularly.",
}


# Habitat group: BoCC5's UK breeding habitat (the groupings behind the UK's farmland,
# woodland and wetland bird indicators); lifestyle: AVONET (e.g. "Aerial"). Built by
# scripts/validate_species_tables.py into species_traits.json.
TRAITS_PATH = APP_DIR / "species_traits.json"
HABITAT_ORDER = ["Lowland wetland", "Urban", "Coastal", "Farmland", "Upland", "Woodland",
                 "No single habitat", "Not assessed"]
HABITAT_COLORS = {  # validated categorical palette, kept in its fixed order
    "Lowland wetland": "#2a78d6", "Urban": "#eb6834", "Coastal": "#1baf7a", "Farmland": "#eda100",
    "Upland": "#e87ba4", "Woodland": "#008300", "No single habitat": "#a3a196", "Not assessed": "#c4c3ba",
}
HABITAT_HELP = ("UK breeding habitat from Birds of Conservation Concern 5: the groupings behind the "
                "government's farmland, woodland and wetland bird indicators. 'No single habitat' covers "
                "widespread generalists (e.g. Magpie, Swallow) and birds that only visit outside the "
                "breeding season.")


@st.cache_data(max_entries=2, show_spinner=False)
def _load_species_traits(path, mtime_ns, size):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return {}


def species_traits():
    """{Latin name: {"habitat": ..., "lifestyle": ...}} ({} if the file is missing)."""
    return _load_species_traits(*file_cache_signature(TRAITS_PATH)) if TRAITS_PATH.exists() else {}


def habitat_of(sci_names):
    """Habitat group for each Latin name in a Series (Not assessed if unknown)."""
    traits = species_traits()
    return sci_names.astype(str).map(lambda s: traits.get(s, {}).get("habitat", "Not assessed"))


# UK breeding population changes from the BTO/JNCC/RSPB Breeding Bird Survey (Massimino et al.
# 2025), built by scripts/build_bbs_trends.py: {"species": {Latin name: {...}}, "withheld": [...]}.
BBS_TRENDS_PATH = APP_DIR / "species_bbs_trends.json"


@st.cache_data(max_entries=2, show_spinner=False)
def _load_bbs_trends(path, mtime_ns, size):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return {}


def bbs_trends():
    return _load_bbs_trends(*file_cache_signature(BBS_TRENDS_PATH)) if BBS_TRENDS_PATH.exists() else {}


def _pct(v):
    return f"{v:+,d}%".replace("-", "−")


def bbs_index_chart(yearly, trend_end, com):
    """The yearly UK index (1995 = 100): each year's survey as dots, the smoothed trend as a line."""
    years, idx, smooth = yearly["years"], yearly["index"], yearly["smooth"]
    to_end = [k for k, y in enumerate(years) if y <= trend_end]

    def vs_base(v):
        return "the 1995 level" if round(v) == 100 else f"{abs(v - 100):.0f}% {'above' if v > 100 else 'below'} 1995"
    fig = go.Figure()
    fig.add_hline(y=100, line=dict(color="rgba(30,42,43,0.35)", width=1, dash="dot"))
    fig.add_trace(go.Scatter(
        x=years, y=idx, mode="markers", name="Each year's survey",
        marker=dict(size=8, color="rgba(46,125,140,0.30)", line=dict(width=0)),
        customdata=[vs_base(v) for v in idx],
        hovertemplate="%{x}: %{y:.0f} (%{customdata})<extra>That year's survey</extra>"))
    fig.add_trace(go.Scatter(
        x=[years[k] for k in to_end], y=[smooth[k] for k in to_end], mode="lines", name="Smoothed trend",
        line=dict(color="#2E7D8C", width=2.5, shape="spline"),
        customdata=[vs_base(smooth[k]) for k in to_end],
        hovertemplate="%{x}: %{y:.0f} (%{customdata})<extra>Smoothed trend</extra>"))
    fig = style_fig(fig)
    fig.update_layout(height=410, margin=dict(l=8, r=8, t=36, b=8), hovermode="closest")
    fig.update_xaxes(dtick=5, range=[years[0] - 0.7, years[-1] + 0.7])
    fig.update_yaxes(title_text="UK index (1995 = 100)", rangemode="tozero")
    st.plotly_chart(fig, width="stretch", key=f"bbs_index_{com}", config={"displayModeBar": False})


def bbs_trend_section(sci, com):
    """UK breeding population change for one species: a sentence, then one figure per period."""
    data = bbs_trends()
    entry = data.get("species", {}).get(sci)
    st.subheader("UK population trend")
    if not entry or not entry.get("trends"):
        if sci in data.get("withheld", []):
            st.caption("The Breeding Bird Survey doesn't publish figures for this species: it withholds "
                       "species whose UK breeding sites are rare or sensitive.")
        elif data:
            st.caption("The Breeding Bird Survey doesn't publish a UK trend for this species: it's too "
                       "scarce in the survey squares, or doesn't breed in the UK.")
        else:
            st.caption("UK population trends aren't available just now.")
        return
    trends = entry["trends"]

    def verb(t):
        if not t["clear"]:
            return "shown no clear change"
        return f"{'risen' if t['change'] > 0 else 'fallen'} by {abs(t['change']):,}%"
    longest = trends[0]
    sentence = f"UK breeding numbers have **{verb(longest)}** since {longest['from']}"
    ten = next((t for t in trends if t["to"] - t["from"] == 10), None)
    if ten is not None and ten is not longest:
        if not ten["clear"]:
            sentence += ", with no clear change over the last 10 years"
        elif longest["clear"] and (ten["change"] > 0) == (longest["change"] > 0):
            sentence += f", and by {abs(ten['change']):,}% over the last 10 years"
        else:
            sentence += f", but have {verb(ten)} over the last 10 years"
    st.markdown(sentence + ".")
    yearly = entry.get("yearly")
    if yearly:
        fig_col, fig_area = st.columns([1, 2.2], gap="medium")
        metric_cols = [fig_col] * len(trends)
    else:
        metric_cols = st.columns(len(trends))
    for col, t in zip(metric_cols, trends):
        rng = (f"{_pct(t['lcl'])} to {_pct(t['ucl'])}" if t["lcl"] is not None and t["ucl"] is not None
               else f"at least {_pct(t['lcl'])}" if t["lcl"] is not None else "not available")
        if t["clear"]:
            col.metric(f"{t['from']}–{t['to']}", _pct(t["change"]),
                       help=f"Change in the UK breeding population, {t['from']}–{t['to']}. 95% confidence "
                            f"range: {rng}.")
        else:
            col.metric(f"{t['from']}–{t['to']}", "Unclear",
                       help=f"Estimated {_pct(t['change'])}, but the 95% confidence range ({rng}) includes no "
                            "change, so it isn't statistically clear.")
    if yearly:
        with fig_area:
            bbs_index_chart(yearly, trends[0]["to"], com)
    st.caption(f"From the BTO/JNCC/RSPB Breeding Bird Survey: volunteers count birds in about 3,500 random "
               f"1 km squares each spring, and the {com} is recorded in about {entry['squares']:,} of them a "
               "year. These are changes in the UK breeding population as a whole, not in your area. Hover "
               "over a figure for its uncertainty range."
               + (" The chart is an index of how many were counted each year, rebuilt from the survey's "
                  "published counts with the BTO's method (the figures are the BTO's own): 100 is the "
                  "1995 level, so 50 means half as many." if yearly else ""))


def aerial_insectivores():
    """Species that feed on insects on the wing: AVONET lifestyle Aerial and diet Invertivore."""
    traits = species_traits()
    cat = species_catalog
    return sorted(cat.loc[cat["Diet"].astype(str).eq("Invertivore")
                          & cat["Sci_Name"].astype(str).map(lambda s: traits.get(s, {}).get("lifestyle") == "Aerial"),
                          "Com_Name"].astype(str).unique())


SPECIES_COLOUR_OPTIONS = ["Conservation", "UK status", "Diet", "Habitat"]


def species_attributes(names):
    """UK status, diet, conservation and habitat for each species name (a DataFrame indexed by name)."""
    cat = species_catalog.drop_duplicates("Com_Name").set_index(species_catalog.drop_duplicates("Com_Name")["Com_Name"].astype(str))
    names = [str(n) for n in names]
    out = pd.DataFrame(index=names)
    out["UK status"] = [str(cat.at[n, "UK_Status"]) if n in cat.index else "Review Recording" for n in names]
    out["Diet"] = [str(cat.at[n, "Diet"]) if n in cat.index else "Unclassified" for n in names]
    out["Conservation"] = [str(cat.at[n, "Conservation"]) if n in cat.index else "Not assessed" for n in names]
    sci = pd.Series([str(cat.at[n, "Sci_Name"]) if n in cat.index else "" for n in names], index=names)
    out["Habitat"] = habitat_of(sci).values
    return out


def colour_by_control(key):
    """Compact 'Colour by' dropdown at the right of a species chart; defaults to Conservation."""
    if st.session_state.get(key) not in SPECIES_COLOUR_OPTIONS:  # e.g. "None" from before
        st.session_state[key] = SPECIES_COLOUR_OPTIONS[0]
    _, right = st.columns([3, 1])
    with right:
        return st.selectbox("Colour by", SPECIES_COLOUR_OPTIONS, key=key,
                            help="Colour each species by its conservation list (BoCC5), UK status, diet "
                                 "(AVONET) or UK breeding habitat. Hover over a species to see all four.")


def attribute_colours(choice, values):
    """(colour map, ordered categories) for one attribute, covering `values`."""
    values = [v for v in dict.fromkeys(values)]
    if choice == "UK status":
        return status_color_map(values), ([v for v in UK_STATUS_ORDER if v in values]
                                          + sorted(v for v in values if v not in UK_STATUS_ORDER))
    if choice == "Diet":
        return DIET_COLORS, [d for d in DIET_COLORS if d in values]
    if choice == "Conservation":
        return CONSERVATION_COLORS, [c for c in CONSERVATION_ORDER if c in values]
    if choice == "Habitat":
        return HABITAT_COLORS, [h for h in HABITAT_ORDER if h in values]
    return {}, []


def species_hover_lines(attrs):
    """One hover line per species: 'Resident · Invertivore · Red-listed · Woodland'."""
    return [" · ".join([r["UK status"], r["Diet"],
                        r["Conservation"] + ("-listed" if r["Conservation"] in ("Red", "Amber", "Green") else ""),
                        r["Habitat"]]) for _, r in attrs.iterrows()]


def text_on(hex_colour):
    """Dark or white text, whichever reads better on a coloured badge."""
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#1a1a19" if lum > 0.55 else "#ffffff"


def colour_key(choice, colours, order):
    """Small legend of coloured dots, for charts that colour species labels rather than marks."""
    st.markdown(" &nbsp; ".join(f'<span style="color:{colours.get(c, "#8c9c8c")} !important;font-size:1.1em">●</span> {html.escape(c)}'
                                for c in order), unsafe_allow_html=True)


def conservation_key():
    """Expandable panel explaining the Red/Amber/Green lists, for charts that use them."""
    with st.expander("What the Red, Amber and Green lists mean"):
        for cat in CONSERVATION_ORDER:
            st.markdown(f'<span style="display:inline-block;width:0.8em;height:0.8em;border-radius:2px;'
                        f'background:{CONSERVATION_COLORS[cat]};margin-right:6px"></span>'
                        f'**{cat}**: {CONSERVATION_DEFINITIONS[cat]}', unsafe_allow_html=True)
        st.caption("Birds of Conservation Concern 5 (Stanbury et al. 2021), the UK's joint review by "
                   "the BTO, RSPB, JNCC and others. See Data Quality → Methods for the source.")
METHODS_PATH = APP_DIR / "methods.md"


# ---- Detection recordings (clips uploaded to R2 by scripts/upload_clips_to_r2.py) ----
def safe_clip_name(file_name):
    """URL-safe clip name. Must match safe_name() in scripts/upload_clips_to_r2.py."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", file_name)


@st.cache_resource
@st.cache_resource(show_spinner=False)
def r2_client(account_id, access_key_id, secret_access_key):
    """One shared R2 connection for the whole app.

    Creating a boto3 client loads Amazon's service definitions (tens of MB), and
    clients made repeatedly aren't fully freed, so making a new one for every clip
    or answer grew memory by ~100 MB per calibration answer until the app was killed.
    boto3 clients are thread-safe, so one can be shared by every visitor.
    """
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        region_name="auto",
    )


def r2_client_from_settings(cfg):
    return r2_client(cfg["account_id"], cfg["access_key_id"], cfg["secret_access_key"])


@st.cache_data(ttl=900, show_spinner=False)
def _fetch_clip_keys(account_id, access_key_id, secret_access_key, bucket, prefix):
    """Clip keys from the manifest the Pi uploads each night (raises if it's missing).

    Failures aren't cached by st.cache_data, so a missing manifest is retried on
    the next page load instead of hiding playback until the cache expires.
    """
    obj = r2_client(account_id, access_key_id, secret_access_key).get_object(
        Bucket=bucket, Key=f"{prefix}/manifest.json")
    return frozenset(json.loads(obj["Body"].read())["clips"])


def load_clip_keys(account_id, access_key_id, secret_access_key, bucket, prefix):
    try:
        return _fetch_clip_keys(account_id, access_key_id, secret_access_key, bucket, prefix)
    except Exception:
        return frozenset()


def clips_prefix(cfg):
    return str(cfg.get("clips_prefix", "clips")).strip("/")


def available_clip_keys():
    cfg = r2_settings()
    if cfg is None:
        return frozenset()
    return load_clip_keys(cfg["account_id"], cfg["access_key_id"], cfg["secret_access_key"],
                          cfg["bucket"], clips_prefix(cfg))


@st.cache_data(ttl=3000, show_spinner=False)
def clip_url(key):
    """Temporary link to play a clip straight from R2 (valid for an hour)."""
    cfg = r2_settings()
    return r2_client_from_settings(cfg).generate_presigned_url(
        "get_object", Params={"Bucket": cfg["bucket"], "Key": key}, ExpiresIn=3600)


def find_clips(com_name, start_date=None, end_date=None):
    """A species' detections that have a playable recording, with their R2 keys."""
    keys = available_clip_keys()
    empty = pd.DataFrame(columns=["Date", "Time", "Confidence", "key"])
    if not keys:
        return empty
    sql = "SELECT Date, Time, Confidence, File_Name FROM detections WHERE Com_Name = ?"
    params = [com_name]
    if start_date is not None:
        sql += " AND Date >= ?"
        params.append(str(start_date))
    if end_date is not None:
        sql += " AND Date <= ?"
        params.append(str(end_date))
    with sqlite_connection(DB_PATH) as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    if df.empty:
        return empty
    prefix = clips_prefix(r2_settings())
    df["key"] = prefix + "/" + df["Date"].astype(str) + "/" + df["File_Name"].map(safe_clip_name)
    return df[df["key"].isin(keys)].drop(columns="File_Name")


def pick_clips(clips, best=3, latest=3):
    """The highest-confidence clips plus the most recent ones, without repeats."""
    top = clips.sort_values("Confidence", ascending=False).head(best).assign(why="Best")
    recent = (clips.sort_values(["Date", "Time"], ascending=False)
              .loc[lambda d: ~d["key"].isin(top["key"])].head(latest).assign(why="Latest"))
    return pd.concat([top, recent])


def show_clips(clips, per_row=3):
    """Audio players with date, time and confidence, laid out in a grid."""
    rows = list(clips.itertuples())
    for start in range(0, len(rows), per_row):
        cols = st.columns(per_row)
        for col, r in zip(cols, rows[start:start + per_row]):
            with col:
                when = pd.to_datetime(r.Date)
                label = f"{when:%a %d %b %Y} · {str(r.Time)[:5]} · {r.Confidence:.0%} confident"
                if getattr(r, "why", None):
                    label = f"**{r.why}** · {label}"
                st.caption(label)
                st.audio(clip_url(r.key), format="audio/mpeg")


def database_cache_signature(db_path):
    stat = db_path.stat()
    return str(db_path), stat.st_mtime_ns, stat.st_size


def file_cache_signature(path):
    stat = path.stat()
    return str(path), stat.st_mtime_ns, stat.st_size


def sqlite_connection(db_path):
    return sqlite3.connect(f"file:{pathlib.Path(db_path).resolve()}?mode=ro", uri=True)


def sql_where_clause(
    min_conf=None,
    species=(),
    sci_names=None,
    start_date=None,
    end_date=None,
    years=(),
    months=(),
):
    clauses = []
    params = []
    if min_conf is not None:
        clauses.append("Confidence >= ?")
        params.append(float(min_conf))
    if species:
        clauses.append(f"Com_Name IN ({','.join('?' for _ in species)})")
        params.extend(species)
    if sci_names is not None:
        if sci_names:
            clauses.append(f"Sci_Name IN ({','.join('?' for _ in sci_names)})")
            params.extend(sci_names)
        else:
            clauses.append("1 = 0")
    if start_date is not None:
        clauses.append("Date >= ?")
        params.append(str(start_date))
    if end_date is not None:
        clauses.append("Date <= ?")
        params.append(str(end_date))
    if years:
        year_values = tuple(str(year) for year in years)
        clauses.append(f"substr(Date, 1, 4) IN ({','.join('?' for _ in year_values)})")
        params.extend(year_values)
    if months:
        month_values = tuple(f"{int(month):02d}" for month in months)
        clauses.append(f"substr(Date, 6, 2) IN ({','.join('?' for _ in month_values)})")
        params.extend(month_values)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


@st.cache_resource(max_entries=1)
def load_species_catalog(
    db_path,
    db_mtime_ns,
    db_size,
    status_path,
    status_mtime_ns,
    status_size,
    diet_path,
    diet_mtime_ns,
    diet_size,
    conservation_path=None,
    conservation_mtime_ns=None,
    conservation_size=None,
):
    with sqlite_connection(db_path) as conn:
        catalog = pd.read_sql_query(
            "SELECT DISTINCT Sci_Name, Com_Name FROM detections",
            conn,
        )

    meta = pd.read_excel(status_path)
    meta = meta.rename(columns={
        "Latin Name":  "Sci_Name",
        "Common Name": "UK_Common_Name",
        "Status":      "UK_Status",
    })
    meta = meta[["Sci_Name", "UK_Common_Name", "UK_Status"]].drop_duplicates()

    catalog = catalog.merge(meta, on="Sci_Name", how="left")
    catalog["UK_Status"] = catalog["UK_Status"].fillna("Review Recording")
    try:
        with open(diet_path) as diet_file:
            diet_map = json.load(diet_file)
    except (FileNotFoundError, json.JSONDecodeError):
        diet_map = {}
    # species_diet.json first; otherwise AVONET's diet from species_traits.json, so a species
    # heard for the first time gets its published diet without anyone editing anything.
    try:
        avonet_diet = {k: v["diet"] for k, v in json.loads(TRAITS_PATH.read_text()).items() if "diet" in v}
    except (OSError, ValueError):
        avonet_diet = {}
    catalog["Diet"] = (catalog["Sci_Name"].map(diet_map)
                       .fillna(catalog["Sci_Name"].map(avonet_diet)).fillna("Unclassified"))
    try:
        with open(conservation_path) as cons_file:
            cons_map = json.load(cons_file)
    except (TypeError, FileNotFoundError, json.JSONDecodeError):
        cons_map = {}
    catalog["Conservation"] = catalog["Sci_Name"].map(cons_map).fillna("Not assessed")
    text_columns = ["Sci_Name", "Com_Name", "UK_Common_Name", "UK_Status", "Diet", "Conservation"]
    catalog[text_columns] = catalog[text_columns].astype("string[pyarrow]")
    return catalog


# ---- Reviewing recordings ----
# ---- Spectrograms (drawn from the audio, so nothing extra is stored) ----
SPEC_MAX_KHZ = 12          # bird song sits well below this
SPEC_MAX_SECONDS = 12      # reference recordings can run for minutes; show the start
SPEC_MAX_BYTES = 8_000_000
SPEC_SCALE = [[0.0, "#FFFDF8"], [0.35, "#D7E8E9"], [0.6, "#5E9EA7"], [0.8, "#1F5A66"], [1.0, "#0F2B31"]]
WIKI_HEADERS = {"User-Agent": "GardenBirdDashboard/1.0 (https://github.com/emjgood1995/bird-dashboard)"}


def spectrogram_from_audio(raw):
    """Decode MP3/OGG/WAV bytes into a compact spectrogram: (seconds, kHz, dB grid)."""
    import io
    import soundfile as sf
    from scipy import signal

    # Decode only the seconds that are drawn: a long reference recording decoded in
    # full can briefly take tens to hundreds of MB.
    with sf.SoundFile(io.BytesIO(raw)) as f:
        sr = f.samplerate
        audio = f.read(frames=int(sr * SPEC_MAX_SECONDS), dtype="float32", always_2d=True).mean(axis=1)
    freqs, times, power = signal.spectrogram(audio, fs=sr, nperseg=1024, noverlap=768)
    keep = freqs <= SPEC_MAX_KHZ * 1000
    db = 10 * np.log10(power[keep] + 1e-12)
    # Treat everything below the recording's typical background level as silence,
    # so calls stand out against the noise instead of a uniformly speckled picture.
    floor = max(np.percentile(db, 60), db.max() - 60)
    db = np.clip(db, floor, db.max())
    step = max(1, db.shape[1] // 400)              # at most ~400 time columns to send to the browser
    return times[::step], freqs[keep] / 1000, db[:, ::step].astype("float32")


@st.cache_data(ttl=7 * 86400, max_entries=60, show_spinner=False)  # ~0.4 MB each
def clip_spectrogram(key):
    cfg = r2_settings()
    raw = r2_client_from_settings(cfg).get_object(Bucket=cfg["bucket"], Key=key)["Body"].read()
    return spectrogram_from_audio(raw)


@st.cache_data(ttl=86400, max_entries=40, show_spinner=False)
def _reference_spectrogram(url):
    resp = requests.get(url, headers=WIKI_HEADERS, timeout=(3, 10), stream=True)
    resp.raise_for_status()
    # Only the first SPEC_MAX_SECONDS are drawn, so a large file (some xeno-canto uploads are
    # 15+ MB WAVs) is cut off after SPEC_MAX_BYTES; MP3, OGG and WAV all decode from a truncated start.
    raw = resp.raw.read(SPEC_MAX_BYTES, decode_content=True)
    resp.close()
    return spectrogram_from_audio(raw)


def reference_spectrogram(url):
    """Spectrogram of a Wikimedia reference, or None if it can't be fetched or decoded.

    Failures aren't cached by st.cache_data, so remember them for this visitor's
    session instead, to avoid retrying Wikimedia on every rerun while it throttles us.
    """
    failed = st.session_state.setdefault("_ref_spec_failed", set())
    if url in failed:
        return None
    try:
        return _reference_spectrogram(url)
    except Exception:
        failed.add(url)
        return None


def show_spectrogram(spec, key):
    """Small spectrogram chart; same time and frequency scales everywhere so they can be compared."""
    times, khz, db = spec
    fig = go.Figure(go.Heatmap(
        x=times, y=khz, z=db, colorscale=SPEC_SCALE, showscale=False,
        hovertemplate="%{x:.1f} s · %{y:.1f} kHz<extra></extra>",
    ))
    fig.update_layout(height=210, margin=dict(l=40, r=8, t=6, b=30),
                      xaxis=dict(title="seconds", ticksuffix="", range=[0, SPEC_MAX_SECONDS]),
                      yaxis=dict(title="kHz", range=[0, SPEC_MAX_KHZ]))
    st.plotly_chart(style_fig(fig), width="stretch", key=key, config={"displayModeBar": False})


@st.cache_data(max_entries=2, show_spinner=False)
def clip_species_names(db_path, db_mtime_ns, db_size):
    """Map clip-file species prefixes (e.g. 'Cettis_Warbler') to (Com_Name, Sci_Name)."""
    with sqlite_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT Com_Name, Sci_Name, MIN(File_Name) FROM detections GROUP BY Com_Name, Sci_Name"
        ).fetchall()
    names = {}
    for com, sci, file_name in rows:
        m = re.match(r"^(.+)-\d+-\d{4}-\d{2}-\d{2}-birdnet-", file_name or "")
        if m:
            names[m.group(1)] = (com, sci)
    return names


# ---- Calibration (Singer et al. 2024 style) ----
# The Pi keeps a random sample of clips per species and confidence band in calib/
# (scripts/upload_clips_to_r2.py, step 4). Listening to them blind gives each
# species' true-positive rate (precision) without assuming anything about it.
CALIB_ANSWERS = {"yes": ":material/check: Yes, it's this species", "no": ":material/close: No, it isn't",
                 "unsure": ":material/help: Can't tell"}


def calib_prefix(cfg):
    return str(cfg.get("calib_prefix", "calib")).strip("/")


@st.cache_data(ttl=900, show_spinner=False)
def _fetch_r2_json(account_id, access_key_id, secret_access_key, bucket, key):
    obj = r2_client(account_id, access_key_id, secret_access_key).get_object(Bucket=bucket, Key=key)
    return json.loads(obj["Body"].read())


def load_r2_json(key, default):
    """A JSON file from R2, or `default` if it's missing (failures aren't cached, so it's retried)."""
    cfg = r2_settings()
    if cfg is None:
        return default
    try:
        return _fetch_r2_json(cfg["account_id"], cfg["access_key_id"], cfg["secret_access_key"],
                              cfg["bucket"], key)
    except Exception:
        return default


def calibration_sample():
    """The random calibration sample as a table: key, species, date, confidence, band."""
    cfg = r2_settings()
    if cfg is None:
        return pd.DataFrame(), []
    manifest = load_r2_json(f"{calib_prefix(cfg)}/manifest.json", {})
    clips = manifest.get("clips", {})
    if not clips:
        return pd.DataFrame(), manifest.get("bands", [])
    names = clip_species_names(*database_cache_signature(DB_PATH))
    rows = []
    for key, (date, species, conf, band) in clips.items():
        com, sci = names.get(species, (species.replace("_", " "), species.replace("_", " ")))
        rows.append({"key": key, "Com_Name": com, "Sci_Name": sci, "Date": date,
                     "Confidence": conf / 100, "band": int(band)})
    return pd.DataFrame(rows), manifest.get("bands", [])


def calibration_answers():
    cfg = r2_settings()
    if cfg is None:
        return {}
    return dict(load_r2_json(f"{calib_prefix(cfg)}/answers.json", {}))


def calibration_later():
    """Clips put aside with "Come back to this", oldest first. Kept apart from the answers,
    so they never count towards accuracy."""
    cfg = r2_settings()
    if cfg is None:
        return []
    return list(load_r2_json(f"{calib_prefix(cfg)}/later.json", []))


def _write_calibration_later(later):
    cfg = r2_settings()
    r2_client_from_settings(cfg).put_object(Bucket=cfg["bucket"], Key=f"{calib_prefix(cfg)}/later.json",
                                            Body=json.dumps(later, indent=1).encode(),
                                            ContentType="application/json")
    _fetch_r2_json.clear()


def save_calibration_later(clip_key, keep=True):
    """Put a clip aside to come back to (or, with keep=False, take it off that list)."""
    _fetch_r2_json.clear()
    later = [k for k in calibration_later() if k != clip_key]
    if keep:
        later.append(clip_key)  # to the back of the list, even if it was already on it
    try:
        _write_calibration_later(later)
        st.session_state["calib_last"] = ("later", clip_key) if keep else None
        st.session_state.pop("calib_error", None)
    except Exception as exc:
        st.session_state["calib_error"] = f"Couldn't save that: {exc}"


def undo_last_calibration():
    last = st.session_state.get("calib_last")
    if isinstance(last, tuple) and last[0] == "later":
        save_calibration_later(last[1], keep=False)
    elif last:
        save_calibration_answer(last, None)


def calibration_status_label(com, prog_row):
    """Short calibration state for the species picker: calibrated, unreliable, in progress…"""
    status = CALIB_RESULTS.get(com, {}).get("status")
    if status == "calibrated":
        return "✓ calibrated"
    if status == "unreliable":
        return "⚠ unreliable"
    if prog_row["answered"] >= prog_row["sampled"]:
        return "all answered, waiting for more clips"
    return "in progress" if prog_row["answered"] else "not started"


def save_calibration_answer(clip_key, answer, instead=None):
    """Record (or with answer=None, undo) a blind answer. Stored in R2, so the app doesn't redeploy.

    `instead` (optional, "no" answers only) is the species the listener thinks it really was.
    It's kept for the "mistaken for" table and comparison species, never for accuracy maths.
    """
    cfg = r2_settings()
    key = f"{calib_prefix(cfg)}/answers.json"
    _fetch_r2_json.clear()
    answers = calibration_answers()
    if answer is None:
        answers.pop(clip_key, None)
    else:
        answers[clip_key] = {"answer": answer, "at": datetime.datetime.now().isoformat(timespec="seconds")}
        if answer == "no" and instead:
            answers[clip_key]["instead"] = instead
    try:
        r2_client_from_settings(cfg).put_object(Bucket=cfg["bucket"], Key=key,
                                                Body=json.dumps(answers, indent=1).encode(),
                                                ContentType="application/json")
        st.session_state["calib_last"] = clip_key if answer is not None else None
        st.session_state.pop("calib_error", None)
    except Exception as exc:
        st.session_state["calib_error"] = f"Couldn't save that answer: {exc}"
    _fetch_r2_json.clear()
    if answer is not None and clip_key in calibration_later():
        try:
            _write_calibration_later([k for k in calibration_later() if k != clip_key])
        except Exception:
            pass  # it would only reappear in the "Come back to" list, already answered


NOT_A_LISTED_SPECIES = ["Not a bird (noise, voice, etc.)", "Another species not listed"]


def site_species():
    """Every species the recorder has saved, as {common name: Latin name}."""
    rows, _ = detection_dimensions(*database_cache_signature(DB_PATH))
    return {com: sci for sci, com in rows}


@st.cache_data(ttl=30 * 86400, show_spinner=False)
def species_families(sci_names):
    """Bird family for each Latin name, from GBIF's backbone taxonomy ({} entries on failure).

    Lets "similar species" include e.g. Blue and Coal Tit for a Great Tit, which are in
    the same family (Paridae) but different genera. Only species names are sent.
    """
    from concurrent.futures import ThreadPoolExecutor

    def lookup(name):
        try:
            r = requests.get("https://api.gbif.org/v1/species/match", headers=WIKI_HEADERS, timeout=(3, 8),
                             params={"name": name, "class": "Aves", "strict": "true"})
            return name, r.json().get("family")
        except Exception:
            return name, None

    with ThreadPoolExecutor(max_workers=12) as pool:
        return {name: fam for name, fam in pool.map(lookup, sci_names) if fam}


GBIF_YEARS = "2005,2025"  # recent records only, so old atlas-era patterns don't dominate


@st.cache_data(ttl=30 * 86400, show_spinner=False)
def gbif_accepted_name(sci_name):
    """The accepted species name in GBIF's backbone for a Latin name (resolving synonyms), or None."""
    try:
        r = requests.get("https://api.gbif.org/v1/species/match", headers=WIKI_HEADERS, timeout=(3, 8),
                         params={"name": sci_name, "class": "Aves"})
        return r.json().get("species")
    except Exception:
        return None


@st.cache_data(ttl=30 * 86400, show_spinner=False)
def gbif_taxon_key(sci_name):
    """GBIF backbone key for a Latin name, or None. Only the species name is sent."""
    try:
        r = requests.get("https://api.gbif.org/v1/species/match", headers=WIKI_HEADERS, timeout=(3, 8),
                         params={"name": sci_name, "class": "Aves", "strict": "true"})
        d = r.json()
        return d.get("speciesKey") or d.get("usageKey")
    except Exception:
        return None


@st.cache_data(ttl=30 * 86400, show_spinner=False)
def gbif_uk_months(taxon_key):
    """UK (country=GB) human-observation records of a taxon in each month, 2005-2025.

    Returns a list of 12 counts (Jan..Dec), or None if GBIF can't be reached.
    """
    try:
        r = requests.get("https://api.gbif.org/v1/occurrence/search", headers=WIKI_HEADERS, timeout=(3, 10),
                         params={"taxonKey": taxon_key, "country": "GB", "limit": 0, "facet": "month",
                                 "facetLimit": 12, "year": GBIF_YEARS, "basisOfRecord": "HUMAN_OBSERVATION"})
        counts = {int(c["name"]): c["count"] for c in r.json()["facets"][0]["counts"]} if r.ok else None
    except Exception:
        return None
    if counts is None:
        return None
    return [counts.get(m, 0) for m in range(1, 13)]


GBIF_AVES_KEY = 212  # class Aves: all bird records, the recorder-effort baseline
GBIF_MIN_RECORDS = 100


def uk_seasonality(sci_name):
    """Each month's share of all UK bird records that are this species, scaled so the peak is 1.

    Dividing by all bird records corrects for recorder effort (more people go birding in
    spring than in November). Returns (index list, total records) or (None, total) when
    there are too few records, or (None, None) if GBIF is unavailable.
    """
    key = gbif_taxon_key(sci_name)
    if not key:
        return None, None
    sp, aves = gbif_uk_months(key), gbif_uk_months(GBIF_AVES_KEY)
    if sp is None or aves is None:
        return None, None
    total = sum(sp)
    if total < GBIF_MIN_RECORDS:
        return None, total
    rate = [s / a if a else 0 for s, a in zip(sp, aves)]
    peak = max(rate) or 1
    return [x / peak for x in rate], total


def seasonality_strip(values, notes):
    """A row of 12 month cells shaded light->dark teal by value (0..1); None = no data."""
    cells = []
    for i, (v, note) in enumerate(zip(values, notes)):
        month = datetime.date(2000, i + 1, 1).strftime("%B")
        if v is None:
            bg, fg = "repeating-linear-gradient(45deg,#EDE6D8 0 4px,#F5F0E6 4px 8px)", "#7d7b72"
        else:
            # Interpolate from a pale tint to the theme teal.
            lo, hi = (0xEA, 0xF2, 0xF3), (0x1F, 0x5C, 0x67)
            rgb = tuple(round(l + (h - l) * v) for l, h in zip(lo, hi))
            bg = "#%02x%02x%02x" % rgb
            fg = text_on(bg)
        cells.append(
            f'<div title="{html.escape(month)}: {html.escape(note)}" style="flex:1;background:{bg};'
            f'color:{fg};text-align:center;padding:7px 0;border-radius:4px;font-size:0.8rem;'
            f'font-weight:600">{month[0]}</div>'
        )
    return f'<div style="display:flex;gap:2px;margin:2px 0 4px">{"".join(cells)}</div>'


def gbif_distribution_map(taxon_key, height=420):
    """Leaflet map of GBIF's UK record density (hex bins) for one taxon. Only the taxon key is sent."""
    tiles = ("https://api.gbif.org/v2/map/occurrence/density/{z}/{x}/{y}@1x.png?srs=EPSG:3857"
             f"&taxonKey={int(taxon_key)}&country=GB&bin=hex&hexPerTile=37&style=classic-noborder.poly")
    st.iframe(f"""
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#m{{margin:0;height:100%;background:#F5F0E6}}</style>
<div id="m"></div>
<script>
  const map = L.map('m', {{scrollWheelZoom: false, maxZoom: 10, minZoom: 4}}).setView([54.6, -3.2], 5);
  L.tileLayer('https://tile.gbif.org/3857/omt/{{z}}/{{x}}/{{y}}@1x.png?style=gbif-light', {{
    attribution: '&copy; OpenMapTiles &copy; OpenStreetMap contributors', maxZoom: 10}}).addTo(map);
  L.tileLayer('{tiles}', {{opacity: 0.8, maxZoom: 10, attribution: 'Records: GBIF'}}).addTo(map);
</script>""", height=height)


# Survey map: per-species Breeding Bird Survey counts by site and year, built by
# scripts/build_bbs_maps.py. The browser bins sites into hexagons on GBIF's own grid.
BBS_MAPS_DIR = APP_DIR / "bbs_maps"
BBS_MAP_CAPTION = (
    "Birds counted per surveyed 1 km square in each hexagon, over three years, from the BTO/JNCC/RSPB "
    "Breeding Bird Survey's spring counts. Grey: squares surveyed but none counted; blank: no squares "
    "surveyed. The colour classes stay the same every year, so years can be compared. Hexagons are on "
    "GBIF's grid, about 20 km across (40 km zoomed out); each holds only a few survey squares, so single "
    "hexagons are noisy: look for broad patterns. Press ▶ to play through the years.")


def bbs_map_file(code):
    return BBS_MAPS_DIR / f"{re.sub(r'[^A-Za-z0-9]', '_', str(code))}.json.gz"


@st.cache_data(max_entries=4, show_spinner=False)
def _bbs_map_json(path, mtime_ns, size):
    """The file's JSON as text, ready to drop into the map's page."""
    return gzip.decompress(pathlib.Path(path).read_bytes()).decode()


def bbs_survey_map(code, com, height=470):
    """Breeding Bird Survey counts in GBIF-style hexagons, with a year slider and play button.

    Hexagons follow GBIF's density-map grid exactly (flat-topped, 38 columns per 4,096-unit Web
    Mercator tile, one worldwide lattice per zoom), so they line up with the GBIF map. Each shows
    birds counted per surveyed square over a three-year window; the colour classes are fixed per
    species across all years, so years can be compared.
    """
    sites = _bbs_map_json(*file_cache_signature(BBS_MAPS_DIR / "sites.json.gz"))
    counts = _bbs_map_json(*file_cache_signature(bbs_map_file(code)))
    st.iframe(f"""
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html,body{{margin:0;height:100%;background:#F5F0E6;font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:#1E2A2B}}
  #m{{height:calc(100% - 52px)}}
  #bar{{display:flex;align-items:center;gap:12px;height:52px;padding:0 6px}}
  #play{{border:1px solid rgba(30,42,43,.25);background:#FFFDF8;border-radius:8px;width:38px;height:32px;cursor:pointer;font-size:15px;color:#1E2A2B}}
  #yr{{flex:1;accent-color:#2E7D8C}}
  #lab{{min-width:78px;font-weight:600;font-variant-numeric:tabular-nums;text-align:right}}
  .lg{{background:rgba(255,253,248,.92);padding:7px 9px;border-radius:8px;font-size:12px;line-height:18px;box-shadow:0 1px 3px rgba(0,0,0,.15)}}
  .lg i{{display:inline-block;width:14px;height:11px;margin-right:6px;vertical-align:-1px;opacity:.85}}
</style>
<div id="m"></div>
<div id="bar"><button id="play" title="Play through the years">▶</button>
  <input id="yr" type="range" aria-label="Years"><span id="lab"></span></div>
<script>
const S = {sites}, C = {counts};
const YEARS = S.years, NY = YEARS.length, SITES = S.sites;
const cnt = new Map(); let k = 0;
for (let i = 0; i < C.key.length; i++) {{ k += C.key[i]; cnt.set(k, C.count[i]); }}
const COLORS = ["#ffffb2", "#fecc5c", "#fd8d3c", "#f03b20", "#bd0026"], NONE = "#8f9a99";
const E = 4096, DX = E / 38, R = DX / 1.5, H = R * Math.sqrt(3);
function proj(lat, lon, z) {{
  const s = E * 2 ** z, r = lat * Math.PI / 180;
  return [(lon + 180) / 360 * s, (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * s];
}}
function unproj(x, y, z) {{
  const s = E * 2 ** z, n = Math.PI - 2 * Math.PI * y / s;
  return [180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n))), x / s * 360 - 180];
}}
function hexOf(x, y) {{  // nearest lattice centre = the hexagon containing the point
  let best = null, bd = Infinity;
  for (let K = Math.round(x / DX) - 1; K <= Math.round(x / DX) + 1; K++) {{
    const sh = (K & 1) ? 0.5 : 0, J = Math.round(y / H - sh), cx = K * DX, cy = (J + sh) * H;
    const d = (cx - x) ** 2 + (cy - y) ** 2;
    if (d < bd) {{ bd = d; best = [K, J, cx, cy]; }}
  }}
  return best;
}}
// Three-year windows centred on each year from the second to the second-last.
const FRAMES = []; for (let c = 1; c < NY - 1; c++) FRAMES.push(c);
const grids = {{}};
function grid(z) {{
  if (grids[z]) return grids[z];
  const cells = new Map(), siteCell = new Int32Array(SITES.length);
  SITES.forEach((s, i) => {{
    const [x, y] = proj(s[0], s[1], z), [K, J, cx, cy] = hexOf(x, y), id = K + "," + J;
    if (!cells.has(id)) cells.set(id, {{cx, cy, idx: cells.size}});
    siteCell[i] = cells.get(id).idx;
  }});
  const n = cells.size, eff = new Float64Array(n * NY), tot = new Float64Array(n * NY);
  SITES.forEach((s, i) => {{
    for (let y = 0; y < NY; y++) if (s[2] & (1 << y)) {{
      eff[siteCell[i] * NY + y] += (s[3] & (1 << y)) ? 2 : 1;
      tot[siteCell[i] * NY + y] += cnt.get(i * NY + y) || 0;
    }}
  }});
  const val = FRAMES.map(c => {{
    const v = new Float64Array(n).fill(NaN), sq = new Float64Array(n);
    for (let h = 0; h < n; h++) {{
      let e = 0, t = 0;
      for (let y = c - 1; y <= c + 1; y++) {{ e += eff[h * NY + y]; t += tot[h * NY + y]; }}
      if (e > 0) v[h] = t / e; sq[h] = e;
    }}
    return {{v, sq}};
  }});
  const nz = []; val.forEach(f => f.v.forEach(x => {{ if (x > 0) nz.push(x); }}));
  nz.sort((a, b) => a - b);
  const q = p => nz.length ? nz[Math.min(nz.length - 1, Math.floor(p * nz.length))] : 0;
  const breaks = [q(0.2), q(0.4), q(0.6), q(0.8)];
  const polys = [...cells.values()].map(c => {{
    const pts = [[R, 0], [R / 2, H / 2], [-R / 2, H / 2], [-R, 0], [-R / 2, -H / 2], [R / 2, -H / 2]]
      .map(([dx, dy]) => unproj(c.cx + dx, c.cy + dy, z));
    return L.polygon(pts, {{renderer, weight: 0, fillOpacity: 0, interactive: false}});
  }});
  const ids = new Map([...cells.entries()].map(([id, c]) => [id, c.idx]));
  return grids[z] = {{val, breaks, polys, ids}};
}}
const map = L.map('m', {{scrollWheelZoom: false, maxZoom: 8, minZoom: 4}}).setView([54.6, -3.2], 5);
const renderer = L.canvas({{padding: 0.3}});
L.tileLayer('https://tile.gbif.org/3857/omt/{{z}}/{{x}}/{{y}}@1x.png?style=gbif-light', {{
  attribution: '&copy; OpenMapTiles &copy; OpenStreetMap contributors · Survey: BTO/JNCC/RSPB BBS', maxZoom: 8}}).addTo(map);
const layer = L.layerGroup().addTo(map);
const fmt = v => v >= 10 ? v.toFixed(0) : v >= 1 ? v.toFixed(1) : v.toFixed(2);
const legend = L.control({{position: 'bottomright'}});
legend.onAdd = () => {{ const d = L.DomUtil.create('div', 'lg'); d.id = 'lg'; return d; }};
legend.addTo(map);
let shownZ = null, frame = FRAMES.length - 1;
function gridZoom() {{ return Math.max(4, Math.min(5, map.getZoom())); }}
function colour(v, b) {{ let i = 0; while (i < 4 && v > b[i]) i++; return COLORS[i]; }}
function draw() {{
  const z = gridZoom(), g = grid(z), f = g.val[frame];
  if (shownZ !== z) {{
    layer.clearLayers(); g.polys.forEach(p => layer.addLayer(p)); shownZ = z;
    const b = g.breaks, lo = [0].concat(b), hi = b.concat([null]);
    document.getElementById('lg').innerHTML = '<b>Birds per surveyed square</b><br>' +
      COLORS.map((c, i) => '<i style="background:' + c + '"></i>' + (hi[i] === null ? 'over ' + fmt(lo[i])
        : (i === 0 ? 'up to ' : fmt(lo[i]) + '–') + fmt(hi[i]))).reverse().join('<br>') +
      '<br><i style="background:' + NONE + ';opacity:.45"></i>none counted';
  }}
  g.polys.forEach((p, h) => {{
    const v = f.v[h];
    if (isNaN(v)) p.setStyle({{fillOpacity: 0}});
    else p.setStyle(v > 0 ? {{fillColor: colour(v, g.breaks), fillOpacity: 0.8}} : {{fillColor: NONE, fillOpacity: 0.3}});
  }});
  const c = FRAMES[frame];
  document.getElementById('lab').textContent = YEARS[c - 1] + '–' + String(YEARS[c + 1]).slice(2);
  if (lastLL) showTip(lastLL);
}}
const tip = L.tooltip({{direction: 'top', offset: [0, -6]}});
function showTip(latlng) {{
  const g = grids[shownZ]; if (!g || !latlng) return;
  const [x, y] = proj(latlng.lat, latlng.lng, shownZ), [K, J] = hexOf(x, y), h = g.ids.get(K + ',' + J);
  const f = g.val[frame], v = h === undefined ? NaN : f.v[h];
  if (isNaN(v)) {{ map.closeTooltip(tip); return; }}
  const c = FRAMES[frame], sq = f.sq[h];
  tip.setLatLng(latlng).setContent('<b>' + YEARS[c - 1] + '–' + YEARS[c + 1] + '</b><br>' +
    (v > 0 ? fmt(v) + ' birds per surveyed square' : 'Surveyed, none counted') + '<br>' +
    sq + ' square-year' + (sq === 1 ? '' : 's') + ' surveyed');
  if (!map.hasLayer(tip)) tip.addTo(map);
}}
let lastLL = null;
map.on('mousemove', e => {{ lastLL = e.latlng; showTip(lastLL); }});
map.on('mouseout', () => {{ lastLL = null; map.closeTooltip(tip); }});
const yr = document.getElementById('yr');
yr.min = 0; yr.max = FRAMES.length - 1; yr.value = frame;
yr.oninput = () => {{ frame = +yr.value; draw(); }};
let timer = null;
document.getElementById('play').onclick = function () {{
  if (timer) {{ clearInterval(timer); timer = null; this.textContent = '▶'; return; }}
  if (frame === FRAMES.length - 1) frame = 0;
  this.textContent = '❚❚';
  timer = setInterval(() => {{
    yr.value = frame; draw();
    if (frame >= FRAMES.length - 1) {{ clearInterval(timer); timer = null; document.getElementById('play').textContent = '▶'; }}
    else frame++;
  }}, 650);
}};
map.on('zoomend', draw);
draw();
</script>""", height=height)


@st.cache_data(max_entries=2, show_spinner=False)
def species_detection_counts(db_path, db_mtime_ns, db_size):
    with sqlite_connection(db_path) as conn:
        return dict(conn.execute("SELECT Com_Name, COUNT(*) FROM detections GROUP BY Com_Name").fetchall())


def comparison_species(com_name, sci_name, cal, limit=4):
    """Species to compare against when judging a clip of `com_name`.

    Chosen per species, never per clip, so they carry no hint about any one clip:
    species the listener has said its clips really were ("you said ×N"), then close
    relatives recorded at this site: same genus first, then same family (GBIF), the
    commoner species here first as they're the likelier confusions.
    """
    species = site_species()
    out = []
    if "instead" in cal.columns:
        said = cal.loc[(cal["Com_Name"] == com_name) & cal["instead"].notna(), "instead"].value_counts()
        for other, n in said.items():
            if other in species and other != com_name:
                out.append({"com": other, "sci": species[other], "why": f"you said ×{n}"})
    counts = species_detection_counts(*database_cache_signature(DB_PATH))
    by_commonness = sorted(species.items(), key=lambda kv: -counts.get(kv[0], 0))
    genus = sci_name.split(" ")[0]
    families = species_families(tuple(sorted(species.values())))
    family = families.get(sci_name)
    for label, same in (("same genus", lambda s: s.split(" ")[0] == genus),
                        ("same family", lambda s: family is not None and families.get(s) == family)):
        for other, other_sci in by_commonness:
            if same(other_sci) and other != com_name and other not in {o["com"] for o in out}:
                out.append({"com": other, "sci": other_sci, "why": label})
    return out[:limit]


def calibration_waiting():
    """Unanswered calibration clips: (waiting in total, waiting from the newest night, species in that night)."""
    cal, _ = calibration_sample()
    if cal.empty:
        return 0, 0, 0
    answers = calibration_answers()
    waiting = cal[~cal["key"].isin(answers.keys())]
    newest = waiting[waiting["Date"] == cal["Date"].max()]
    return len(waiting), len(newest), newest["Com_Name"].nunique()


def open_calibration_queue():
    """Button callback: jump to Data Quality → Calibrate, newest clips first."""
    st.session_state["page"] = "Data Quality"
    st.session_state["pagetabs_dataquality"] = "Calibrate"
    st.session_state["calib_mode"] = "Newest first"


def wilson_interval(successes, n, z=1.96):
    """95% Wilson score interval for a proportion (behaves sensibly for small samples)."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


# ---- Per-species rules from the calibration answers (Singer et al. 2024 method) ----
CALIB_TARGET = 0.90          # precision a rule must reach (agreed)
CALIB_MIN_ANSWERED = 40      # answered clips before a species can be judged (agreed)
CALIB_MIN_BANDS = 4          # ... spread across at least this many confidence bands
CALIB_MIN_SUPPORT = 10       # answered clips a rule must keep, so it can't pass on a lucky few
CONTEXT_WINDOWS = [("9 seconds", 9), ("1 minute", 60), ("10 minutes", 600), ("1 hour", 3600), ("24 hours", 86400)]


@st.cache_data(max_entries=8, show_spinner=False)
def species_detections(db_path, db_mtime_ns, db_size, com_name):
    """All of a species' detections in time order, with seconds since 1970 for window maths."""
    with sqlite_connection(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT rowid AS rid, Date, Time, Confidence, File_Name FROM detections WHERE Com_Name = ?",
            conn, params=(com_name,))
    df["t"] = (pd.to_datetime(df["Date"] + " " + df["Time"]) - pd.Timestamp("1970-01-01")).dt.total_seconds()
    return df.sort_values("t").reset_index(drop=True)


def context_features(t, conf):
    """Singer et al.'s "aggregated time-series features" for each detection.

    For windows of ±9 s … ±24 h around each detection: how many other detections of
    the same species there were, how many scored ≥0.80/0.90/0.95, and their average
    score; plus the detection's own score. Cumulative sums keep this exact and fast.
    """
    t = np.asarray(t, dtype=float)
    conf = np.asarray(conf, dtype=float)
    feats = {"score": conf}
    hits = {thr: np.concatenate([[0], np.cumsum(conf >= thr)]) for thr in (0.80, 0.90, 0.95)}
    total = np.concatenate([[0.0], np.cumsum(conf)])
    for label, width in CONTEXT_WINDOWS:
        lo = np.searchsorted(t, t - width, side="left")
        hi = np.searchsorted(t, t + width, side="right")
        n = hi - lo - 1
        feats[f"n|{label}"] = n
        for thr, cum in hits.items():
            feats[f"n{int(thr * 100)}|{label}"] = cum[hi] - cum[lo] - (conf >= thr)
        feats[f"mean|{label}"] = np.where(n > 0, (total[hi] - total[lo] - conf) / np.maximum(n, 1), 0.0)
    return pd.DataFrame(feats)


def describe_condition(feature, cut):
    if feature == "score":
        return f"score ≥ {cut:.2f}"
    kind, window = feature.split("|")
    if kind == "mean":
        return f"other detections within {window} average ≥ {cut:.2f}"
    n = int(cut)
    noun = "other detection" + ("s" if n != 1 else "")
    if kind == "n":
        return f"≥{n} {noun} within {window}"
    return f"≥{n} {noun} scoring ≥{int(kind[1:]) / 100:.2f} within {window}"


def describe_rule(rule):
    return "Keep every detection" if not rule else " and ".join(describe_condition(f, c) for f, c in rule)


def candidate_conditions(sample_feats):
    conds = []
    for col in sample_feats.columns:
        vals = sample_feats[col].to_numpy(dtype=float)
        if col == "score":  # the score is the main lever, so try every value in the sample
            cuts = set(np.round(vals, 2))
        else:
            cuts = set(np.round(np.quantile(vals, np.linspace(0.05, 0.95, 10)), 3))
        if col != "score" and not col.startswith("mean"):
            cuts |= {1, 2, 3, 5, 10, 20}
        for cut in sorted(cuts):
            if vals.min() < cut <= vals.max():
                conds.append((col, float(cut)))
    return conds


def weighted_precision(passes, y, w):
    den = float((w * passes).sum())
    return float((w * y * passes).sum()) / den if den else float("nan")


def precision_interval(passes, y, w):
    """95% interval for a weighted precision, using the effective sample size (Kish)."""
    ww = w[passes]
    if len(ww) == 0:
        return (float("nan"), float("nan"))
    p = weighted_precision(passes, y, w)
    n_eff = ww.sum() ** 2 / (ww ** 2).sum()
    return wilson_interval(p * n_eff, n_eff)


def choose_rule(sample_feats, y, w, all_feats_sample):
    """Best rule of up to two conditions: precision ≥ target with enough support, keeping the most detections.

    Returns (rule, retention) or (None, 0) when no rule reaches the target.
    """
    if len(y) and weighted_precision(np.ones(len(y), bool), y, w) >= CALIB_TARGET:
        return [], 1.0  # already accurate enough with no filtering
    conds = candidate_conditions(sample_feats)
    if not conds:
        return None, 0.0
    P = np.array([sample_feats[f].to_numpy() >= c for f, c in conds], dtype=np.float32)
    A = np.array([all_feats_sample[f].to_numpy() >= c for f, c in conds], dtype=np.float32)
    wy = (w * y).astype(np.float32)
    wf = w.astype(np.float32)
    support = P @ P.T
    num = (P * wy) @ P.T
    den = (P * wf) @ P.T
    retention = (A @ A.T) / max(A.shape[1], 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        prec = np.where(den > 0, num / den, 0)
    ok = (support >= CALIB_MIN_SUPPORT) & (prec >= CALIB_TARGET)
    ok &= np.triu(np.ones_like(ok, dtype=bool))  # each pair once; the diagonal is a single condition
    if not ok.any():
        return None, 0.0
    score = np.where(ok, retention + 1e-6 * prec, -1)
    i, j = np.unravel_index(int(score.argmax()), score.shape)
    rule = [conds[i]] if i == j else [conds[i], conds[j]]
    return rule, float(retention[i, j])


def rule_passes(feats, rule):
    keep = np.ones(len(feats), dtype=bool)
    for feature, cut in rule:
        keep &= feats[feature].to_numpy() >= cut
    return keep


@st.cache_data(max_entries=4, show_spinner="Updating calibration…")
def calibration_results(db_path, db_mtime_ns, db_size, manifest_json, answers_json):
    """Per-species calibration outcome from the blind answers. Keyed on the answers, so it
    refreshes whenever a new answer is saved."""
    manifest = json.loads(manifest_json)
    answers = json.loads(answers_json)
    names = clip_species_names(db_path, db_mtime_ns, db_size)
    rows = []
    for key, (date, species, conf, band) in manifest.get("clips", {}).items():
        if key in answers:
            com, sci = names.get(species, (species.replace("_", " "), species.replace("_", " ")))
            rows.append({"key": key, "Com_Name": com, "band": int(band), "answer": answers[key]["answer"]})
    results = {}
    if not rows:
        return results
    answered = pd.DataFrame(rows)
    for com, grp in answered.groupby("Com_Name"):
        counts = grp["answer"].value_counts()
        base = {"answered": len(grp), "bands": int(grp["band"].nunique()), "yes": int(counts.get("yes", 0)),
                "no": int(counts.get("no", 0)), "unsure": int(counts.get("unsure", 0))}
        if len(grp) < CALIB_MIN_ANSWERED or grp["band"].nunique() < CALIB_MIN_BANDS:
            results[com] = {**base, "status": "pending"}
            continue
        det = species_detections(db_path, db_mtime_ns, db_size, com)
        feats = context_features(det["t"], det["Confidence"])
        by_name = {(d, safe_clip_name(f)): i for i, (d, f) in enumerate(zip(det["Date"], det["File_Name"]))}
        idx, keep_rows = [], []
        for r in grp.itertuples():
            date, name = r.key.split("/")[-2:]
            i = by_name.get((date, name))
            if i is not None:
                idx.append(i)
                keep_rows.append(r.Index)
        grp = grp.loc[keep_rows]
        sample_feats = feats.iloc[idx].reset_index(drop=True)
        y = (grp["answer"].to_numpy() == "yes").astype(float)  # "can't tell" counts as not confirmed
        band_totals = species_band_counts(db_path, db_mtime_ns, db_size, com)
        per_band = grp["band"].value_counts()
        w = np.array([band_totals[b] / per_band[b] for b in grp["band"]], dtype=float)
        rng = np.random.default_rng(0)
        sub = feats.iloc[rng.choice(len(feats), size=min(len(feats), 20000), replace=False)]
        all_pass = np.ones(len(y), dtype=bool)
        base_prec = weighted_precision(all_pass, y, w)
        rule, _ = choose_rule(sample_feats, y, w, sub)

        # Honest check: choose the rule on 4/5 of the clips, test it on the other 1/5.
        folds = rng.permutation(len(y)) % 5
        cv_pass = np.zeros(len(y), dtype=bool)
        for k in range(5):
            train, test = folds != k, folds == k
            r_k, _ = choose_rule(sample_feats[train], y[train], w[train], sub)
            if r_k is not None:
                cv_pass[test] = rule_passes(sample_feats[test], r_k)
        result = {**base, "precision_all": base_prec, "precision_all_ci": precision_interval(all_pass, y, w),
                  "cv_precision": weighted_precision(cv_pass, y, w) if cv_pass.any() else float("nan")}
        if rule is None:
            results[com] = {**result, "status": "unreliable", "rule": None}
            continue
        passes = rule_passes(sample_feats, rule)
        results[com] = {
            **result, "status": "calibrated", "rule": rule, "rule_text": describe_rule(rule),
            "precision": weighted_precision(passes, y, w), "precision_ci": precision_interval(passes, y, w),
            "retention": float(rule_passes(feats, rule).mean()),
            "recall_sample": float((y * passes).sum() / y.sum()) if y.sum() else float("nan"),
        }
    return results


@st.cache_data(max_entries=4, show_spinner=False)
def verified_exclusions(db_path, db_mtime_ns, db_size, rules_json):
    """Row ids of detections that fail their species' calibrated rule."""
    rejected = set()
    for com, rule in json.loads(rules_json).items():
        if not rule:
            continue
        det = species_detections(db_path, db_mtime_ns, db_size, com)
        feats = context_features(det["t"], det["Confidence"])
        rejected.update(det.loc[~rule_passes(feats, [tuple(c) for c in rule]), "rid"].tolist())
    return frozenset(rejected)


def current_calibration():
    """Calibration results for the latest answers (empty until species reach the minimum)."""
    cfg = r2_settings()
    if cfg is None:
        return {}
    manifest = load_r2_json(f"{calib_prefix(cfg)}/manifest.json", {})
    answers = calibration_answers()
    if not answers or not manifest:
        return {}
    return calibration_results(*database_cache_signature(DB_PATH),
                               json.dumps(manifest, sort_keys=True), json.dumps(answers, sort_keys=True))


def accuracy_badge(com_name, results):
    """Small HTML badge describing a species' calibration status, or "" if not yet calibrated."""
    r = results.get(com_name)
    if not r or r["status"] == "pending":
        return ""
    if r["status"] == "unreliable":
        return ('<span title="No rule reached 90% correct at this site" style="background:#b4532a;color:#fff !important;'
                'padding:3px 10px;border-radius:8px;font-size:0.85rem;font-weight:600">⚠ Unreliable at this site</span>')
    return ('<span title="Measured by blind calibration" style="background:#3d6b44;color:#fff !important;padding:3px 10px;'
            f'border-radius:8px;font-size:0.85rem;font-weight:600">✓ Calibrated: {r["precision"]:.0%} correct</span>')


@st.cache_data(max_entries=64, show_spinner=False)
def species_band_counts(db_path, db_mtime_ns, db_size, com_name):
    """How many of a species' detections fall in each calibration band (0.70–0.75 … 0.95–1.00)."""
    with sqlite_connection(db_path) as conn:
        conf = pd.read_sql_query("SELECT Confidence FROM detections WHERE Com_Name = ?", conn,
                                 params=(com_name,))["Confidence"]
    bands = np.clip(((conf * 100).round().astype(int) - 70) // 5, 0, 5)
    return [int((bands == b).sum()) for b in range(6)]


@st.cache_data(max_entries=64)
def detection_bounds(db_path, db_mtime_ns, db_size, min_conf=None, species=(), sci_names=None):
    where_sql, params = sql_where_clause(
        min_conf=min_conf,
        species=species,
        sci_names=sci_names,
    )
    with sqlite_connection(db_path) as conn:
        row = conn.execute(
            f"SELECT MIN(Date), MAX(Date), MIN(Confidence), MAX(Confidence) FROM detections{where_sql}",
            params,
        ).fetchone()
    return row


@st.cache_data(max_entries=64)
def detection_dimensions(
    db_path,
    db_mtime_ns,
    db_size,
    min_conf=None,
    species=(),
    sci_names=None,
    start_date=None,
    end_date=None,
):
    where_sql, params = sql_where_clause(
        min_conf=min_conf,
        species=species,
        sci_names=sci_names,
        start_date=start_date,
        end_date=end_date,
    )
    with sqlite_connection(db_path) as conn:
        species_rows = conn.execute(
            f"SELECT DISTINCT Sci_Name, Com_Name FROM detections{where_sql} ORDER BY Com_Name",
            params,
        ).fetchall()
        year_rows = conn.execute(
            f"SELECT DISTINCT CAST(substr(Date, 1, 4) AS INTEGER) FROM detections{where_sql} ORDER BY 1",
            params,
        ).fetchall()
    return tuple(species_rows), tuple(row[0] for row in year_rows if row[0] is not None)


@st.cache_data(max_entries=2)
def station_has_location(db_path, db_mtime_ns, db_size):
    with sqlite_connection(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM detections WHERE Lat IS NOT NULL AND Lon IS NOT NULL LIMIT 1"
        ).fetchone()
    return row is not None


TEXT_COLUMNS = ["Date", "Time", "Sci_Name", "Com_Name"]


def compact_detection_chunk(chunk):
    """Store a chunk of raw detections compactly: Arrow text, 32-bit coordinates.

    Confidence stays 64-bit on purpose: in 32 bits 0.70 becomes 0.6999…, which would
    change which detections pass the confidence slider.
    """
    present = [c for c in TEXT_COLUMNS if c in chunk.columns]
    chunk[present] = chunk[present].astype("string[pyarrow]")
    for col in ("Lat", "Lon"):
        if col in chunk.columns:
            chunk[col] = chunk[col].astype("float32")
    return chunk


def enrich_detection_data(data, species_catalog):
    data = compact_detection_chunk(data)
    data["timestamp"] = pd.to_datetime(data["Date"] + " " + data["Time"], errors="coerce")
    data = data.drop(columns="Time")
    # 32-bit whole numbers: half the memory of the default, with plenty of headroom.
    data["hour"] = data["timestamp"].dt.hour.astype("int32")
    data["week"] = data["timestamp"].dt.isocalendar().week.astype("int32")
    data["month"] = data["timestamp"].dt.month.astype("int32")
    data["year"] = data["timestamp"].dt.year.astype("int32")
    data["month_num"] = data["month"]
    data["date"] = data["timestamp"].dt.date
    data["doy"] = data["timestamp"].dt.day_of_year.astype("int32")
    data["season"] = data["month_num"].map({
        1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring",
        5: "Spring", 6: "Summer", 7: "Summer", 8: "Summer",
        9: "Autumn", 10: "Autumn", 11: "Autumn", 12: "Winter",
    })
    data = data.merge(
        species_catalog[["Sci_Name", "UK_Status", "Diet", "Conservation"]],
        on="Sci_Name",
        how="left",
    )
    # The merge turns the key back into plain Python objects; store it compactly again.
    # (UK_Status, Diet and season already use pandas' compact default text type.)
    data["Sci_Name"] = data["Sci_Name"].astype("string[pyarrow]")
    return data


@st.cache_data(max_entries=2, show_spinner=False)
def one_off_species_days(db_path, db_mtime_ns, db_size):
    """Species-days with exactly one detection, as "Com_Name|YYYY-MM-DD" keys.

    Counted over everything the recorder saved (not the sidebar's filters), so a
    detection's status doesn't change with the confidence slider. Rationale and
    test on this site's data: a bird within range almost always calls more than
    once; certainly-present species had a lone detection on only 3.3% of days.
    """
    with sqlite_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT Com_Name, Date FROM detections GROUP BY Com_Name, Date HAVING COUNT(*) = 1"
        ).fetchall()
    return frozenset(f"{com}|{date}" for com, date in rows)


@st.cache_data(max_entries=2, show_spinner=False)
def recorder_days(db_path, db_mtime_ns, db_size):
    """Every day from the first to the last recording, with its total detections and a status.

    BirdNET-Pi only logs detections, not when it was running, so outages are inferred:
    a day with no detections at all, or with under 20% of the median of the 15 days
    around it (ignoring silent days), is flagged.
    """
    with sqlite_connection(db_path) as conn:
        df = pd.read_sql_query("SELECT Date, COUNT(*) AS n FROM detections GROUP BY Date", conn)
    if df.empty:
        return pd.DataFrame(columns=["date", "n", "status"])
    df["Date"] = pd.to_datetime(df["Date"])
    n = df.set_index("Date")["n"].reindex(pd.date_range(df["Date"].min(), df["Date"].max()), fill_value=0)
    typical = n.where(n > 0).rolling(15, center=True, min_periods=5).median()
    status = np.where(n == 0, "No detections",
                      np.where(n < 0.2 * typical, "Unusually low", "Recording"))
    return pd.DataFrame({"date": n.index, "n": n.to_numpy(), "status": status})


@st.cache_data(max_entries=8, show_spinner=False)
def one_off_detections(db_path, db_mtime_ns, db_size, start_date, end_date):
    """The lone detections themselves (species heard just once that day) in a date range."""
    with sqlite_connection(db_path) as conn:
        return pd.read_sql_query(
            """
            SELECT d.Date, d.Time, d.Com_Name, d.Sci_Name, d.Confidence, d.File_Name
            FROM detections d
            JOIN (SELECT Com_Name, Date FROM detections GROUP BY Com_Name, Date HAVING COUNT(*) = 1) s
              ON s.Com_Name = d.Com_Name AND s.Date = d.Date
            WHERE d.Date BETWEEN ? AND ?
            ORDER BY d.Date DESC, d.Time DESC
            """,
            conn, params=(str(start_date), str(end_date)),
        )


@st.cache_resource(max_entries=2)
def load_detection_rows(
    db_path,
    db_mtime_ns,
    db_size,
    catalog_signature,
    min_conf=None,
    species=(),
    sci_names=None,
    start_date=None,
    end_date=None,
    years=(),
    months=(),
    detection_filter="all",
    calib_rules_json="{}",
):
    where_sql, params = sql_where_clause(
        min_conf=min_conf,
        species=species,
        sci_names=sci_names,
        start_date=start_date,
        end_date=end_date,
        years=years,
        months=months,
    )
    query = (
        "SELECT rowid AS _rid, Date, Time, Sci_Name, Com_Name, Confidence, Lat, Lon "
        f"FROM detections{where_sql}"
    )
    with sqlite_connection(db_path) as conn:
        # Read in chunks and shrink each one straight away, so the full table never
        # exists as bulky Python objects all at once (keeps the peak memory down).
        chunks = [compact_detection_chunk(chunk) for chunk in
                  pd.read_sql_query(query, conn, params=params, chunksize=50_000)]
        if not chunks:
            chunks = [compact_detection_chunk(pd.read_sql_query(query + " LIMIT 0", conn, params=params))]
    data = pd.concat(chunks, ignore_index=True)
    if detection_filter != "all" and len(data):
        keys = data["Com_Name"].astype(str) + "|" + data["Date"].astype(str)
        one_off = keys.isin(one_off_species_days(db_path, db_mtime_ns, db_size))
        if detection_filter == "verified":
            # Calibrated species: their own measured rule. Everything else: the one-off rule.
            rules = json.loads(calib_rules_json)
            calibrated = data["Com_Name"].isin(list(rules))
            failed_rule = data["_rid"].isin(verified_exclusions(db_path, db_mtime_ns, db_size, calib_rules_json))
            drop = (calibrated & failed_rule) | (~calibrated & one_off)
        else:
            drop = one_off
        data = data[~drop].reset_index(drop=True)
    return enrich_detection_data(data.drop(columns="_rid"), species_catalog)


def load_diet_map():
    try:
        with open(DIET_PATH) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def scroll_to_top_on_change(name, value):
    """Jump back to the top of the page when a page or tab selection changes.

    Streamlit keeps the scroll position across reruns, so switching page or tab
    otherwise leaves you partway down the new view.
    """
    last_key = f"_last_view_{name}"
    previous = st.session_state.get(last_key)
    st.session_state[last_key] = value
    if previous is None or previous == value:
        return
    # A fresh number each time, so Streamlit draws a new frame and the script runs again.
    n = st.session_state["_scroll_nonce"] = st.session_state.get("_scroll_nonce", 0) + 1
    # Fixed script written here, never user input, so st.iframe's same-origin access is safe.
    with st.container(key=f"scrolltop_{name}"):
        st.iframe(f"<script>/* {n} */ const m = window.parent.document.querySelector('[data-testid=\"stMain\"]');"
                  "if (m) m.scrollTo({top: 0});</script>", height=1)


def page_tabs(name, views):
    """Full-width tab bar for switching between a page's views.

    `views` maps each view name to (icon, one-line description). Only the
    selected view is rendered, unlike st.tabs, which runs every tab's code.
    Styled by the [class*="st-key-pagetabs_"] CSS rules.
    """
    view = st.radio(
        "View", list(views),
        format_func=lambda v: f"{views[v][0]}  {v}",
        captions=[desc for _, desc in views.values()],
        horizontal=True, key=f"pagetabs_{name}", label_visibility="collapsed",
    )
    scroll_to_top_on_change(f"tab_{name}", view)
    return view




db_signature = database_cache_signature(DB_PATH)
status_signature = file_cache_signature(STATUS_PATH)
diet_signature = file_cache_signature(DIET_PATH)
conservation_signature = file_cache_signature(CONSERVATION_PATH)
catalog_signature = db_signature + status_signature + diet_signature + conservation_signature
species_catalog = load_species_catalog(
    *db_signature,
    *status_signature,
    *diet_signature,
    *conservation_signature,
)


@st.cache_data(ttl=86400)
def fetch_weather(lat: float, lon: float, start_date: str, end_date: str):
    """Fetch historical hourly weather from Open-Meteo and return a DataFrame."""
    url = (
        f"https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={start_date}&end_date={end_date}"
        f"&hourly=temperature_2m,precipitation,wind_speed_10m,cloud_cover,pressure_msl"
        f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,sunrise,sunset"
        f"&timezone=Europe%2FLondon"
    )
    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code != 200:
            return None, None
        data = resp.json()

        hourly = pd.DataFrame({
            "datetime": pd.to_datetime(data["hourly"]["time"]),
            "temperature": data["hourly"]["temperature_2m"],
            "precipitation": data["hourly"]["precipitation"],
            "wind_speed": data["hourly"]["wind_speed_10m"],
            "cloud_cover": data["hourly"]["cloud_cover"],
            "pressure": data["hourly"]["pressure_msl"],
        })
        hourly["date"] = hourly["datetime"].dt.date
        hourly["hour"] = hourly["datetime"].dt.hour

        # Open-Meteo's archive API returns times at the offset it reports in
        # utc_offset_seconds (in practice 0, i.e. GMT, all year, despite the
        # Europe/London timezone parameter). Derive true UTC from that offset,
        # then London local time (BST in summer) to compare with detections,
        # which BirdNET-Pi records in local time.
        _tz_london = ZoneInfo("Europe/London")
        _tz_utc = ZoneInfo("UTC")
        _offset = pd.Timedelta(seconds=data.get("utc_offset_seconds", 0) or 0)
        sunrise_raw = pd.to_datetime(data["daily"]["sunrise"])
        sunset_raw = pd.to_datetime(data["daily"]["sunset"])
        sunrise_utc = sunrise_raw - _offset
        sunset_utc = sunset_raw - _offset
        _to_london = lambda t: t.replace(tzinfo=_tz_utc).astimezone(_tz_london).replace(tzinfo=None)
        sunrise_local = sunrise_utc.map(_to_london)
        sunset_local = sunset_utc.map(_to_london)

        daily = pd.DataFrame({
            "date": pd.to_datetime(data["daily"]["time"]).date,
            "temp_max": data["daily"]["temperature_2m_max"],
            "temp_min": data["daily"]["temperature_2m_min"],
            "precip_sum": data["daily"]["precipitation_sum"],
            "wind_max": data["daily"]["wind_speed_10m_max"],
            # Same clock as the hourly rows (used to look up sunrise weather).
            "sunrise": sunrise_raw,
            "sunset": sunset_raw,
            "sunrise_utc": sunrise_utc,
            "sunset_utc": sunset_utc,
            # London local time: compare these with detection timestamps.
            "sunrise_local": sunrise_local,
            "sunset_local": sunset_local,
        })
        return hourly, daily
    except Exception:
        return None, None


@st.cache_data(ttl=3600)
def fetch_inat_nearby(lat, lon, radius_km=25, days_back=30, per_page=200):
    """Fetch recent bird observations from iNaturalist near a location."""
    d2 = datetime.date.today()
    d1 = d2 - datetime.timedelta(days=days_back)
    url = "https://api.inaturalist.org/v1/observations"
    params = {
        "lat": lat, "lng": lon, "radius": radius_km,
        "iconic_taxa": "Aves",
        "quality_grade": "research",
        "d1": d1.isoformat(), "d2": d2.isoformat(),
        "per_page": per_page,
        "order_by": "observed_on",
        "fields": "taxon,location,observed_on,photos,place_guess,uri",
    }
    try:
        resp = requests.get(url, params=params, timeout=30,
                            headers={"User-Agent": "GardenBirdDashboard/1.0"})
        if resp.status_code != 200:
            return None
        return resp.json()
    except Exception:
        return None


_TZ_LONDON = ZoneInfo("Europe/London")
_TZ_UTC = ZoneInfo("UTC")


def to_utc_hour(ts: pd.Series) -> pd.Series:
    """Convert naive local (Europe/London) detection timestamps to UTC decimal hours."""
    utc_ts = ts.apply(lambda t: t.replace(tzinfo=_TZ_LONDON).astimezone(_TZ_UTC) if pd.notna(t) else t)
    return utc_ts.dt.hour + utc_ts.dt.minute / 60.0


DAILY_PERIOD_OPTIONS = ["Day", "Last 7 days", "Last 30 days"]
VISIBLE_HEADLINE_LIMIT = 10
GARDEN_EVENTS_PATH = pathlib.Path("garden_events.json")


def daily_period_bounds(end_date, period_mode):
    if end_date is None:
        return None, None
    if period_mode == "Last 7 days":
        return end_date - datetime.timedelta(days=6), end_date
    if period_mode == "Last 30 days":
        return end_date - datetime.timedelta(days=29), end_date
    return end_date, end_date


def format_period_label(start_date, end_date):
    if start_date is None or end_date is None:
        return "No dates available"
    if start_date == end_date:
        return end_date.strftime("%A %d %B %Y")
    if start_date.year == end_date.year:
        return f"{start_date.strftime('%d %b')} to {end_date.strftime('%d %b %Y')}"
    return f"{start_date.strftime('%d %b %Y')} to {end_date.strftime('%d %b %Y')}"


def filter_date_window(data, start_date, end_date):
    if start_date is None or end_date is None or len(data) == 0:
        return data.iloc[0:0].copy(deep=False)
    return data[
        (data["timestamp"].dt.date >= start_date) &
        (data["timestamp"].dt.date <= end_date)
    ].copy(deep=False)


@st.cache_data
def load_garden_events():
    try:
        with open(GARDEN_EVENTS_PATH) as f:
            events = json.load(f)
        return events if isinstance(events, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def prepare_news_df(data):
    prepared_columns = {"date", "hour", "year", "month_num", "doy"}
    if prepared_columns.issubset(data.columns) and data["timestamp"].notna().all():
        return data
    news_df = data.dropna(subset=["timestamp"]).copy(deep=False)
    if len(news_df) == 0:
        return news_df
    news_df["date"] = news_df["timestamp"].dt.date
    news_df["hour"] = news_df["timestamp"].dt.hour.astype(int)
    news_df["year"] = news_df["timestamp"].dt.year.astype(int)
    news_df["month_num"] = news_df["timestamp"].dt.month.astype(int)
    news_df["doy"] = news_df["timestamp"].dt.dayofyear.astype(int)
    return news_df


def add_insight(insights, priority, category, headline, detail, species=None, chart=None):
    insight = {
        "priority": priority,
        "category": category,
        "headline": headline,
        "detail": detail,
        "species": species,
    }
    if chart is not None:
        insight["chart"] = chart
    insights.append(insight)


def insight_key(insight):
    return (insight["category"], insight["headline"], insight.get("species"))


def pct_change(current, baseline):
    if baseline is None or baseline == 0 or pd.isna(baseline):
        return None
    return ((current - baseline) / baseline) * 100


def signed_pct_label(value):
    if value is None or pd.isna(value):
        return ""
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.0f}%"


def period_noun(period_days):
    if period_days == 1:
        return "day"
    return f"{period_days}-day period"


def news_season_from_month(month):
    if month in (3, 4, 5):
        return "Spring"
    if month in (6, 7, 8):
        return "Summer"
    if month in (9, 10, 11):
        return "Autumn"
    return "Winter"


def date_label(date_value):
    if pd.isna(date_value):
        return "unknown date"
    if hasattr(date_value, "date"):
        date_value = date_value.date()
    return date_value.strftime("%d %b %Y")


def doy_label(doy):
    if pd.isna(doy):
        return None
    ref = datetime.date(2000, 1, 1) + datetime.timedelta(days=int(round(doy)) - 1)
    return f"{ref.day} {ref.strftime('%b')}"


def event_species_mask(data, event):
    names = data["Com_Name"].fillna("").astype(str)
    names_lower = names.str.lower()
    mask = pd.Series(False, index=data.index)

    exact_names = {str(s).lower() for s in event.get("species", [])}
    if exact_names:
        mask = mask | names_lower.isin(exact_names)

    for term in event.get("match_terms", []):
        term = str(term).strip().lower()
        if term:
            mask = mask | names_lower.str.contains(term, regex=False)

    return mask


def matching_events(species, events, trigger=None, months=None):
    species_lower = str(species).lower()
    matched = []
    for event in events:
        if trigger is not None and event.get("trigger") != trigger:
            continue
        event_months = set(event.get("months", []))
        if months is not None and event_months and not event_months.intersection(months):
            continue

        exact_names = {str(s).lower() for s in event.get("species", [])}
        term_match = any(
            str(term).strip().lower() in species_lower
            for term in event.get("match_terms", [])
            if str(term).strip()
        )
        if species_lower in exact_names or term_match:
            matched.append(event)
    return matched


def comparison_window(all_news, current_news, start_date, end_date, prefer_same_month=True):
    if len(all_news) == 0:
        return all_news.iloc[0:0].copy(deep=False)

    period_days = (end_date - start_date).days + 1
    not_current = ~((all_news["date"] >= start_date) & (all_news["date"] <= end_date))
    comparison = all_news[not_current].copy(deep=False)

    if prefer_same_month and len(current_news):
        months = set(current_news["month_num"].dropna().astype(int).unique().tolist())
        same_month = comparison[comparison["month_num"].isin(months)].copy(deep=False)
        if same_month["date"].nunique() >= max(7, period_days):
            return same_month

    return comparison


def expected_count_for_period(all_news, current_news, start_date, end_date, filter_mask=None):
    period_days = (end_date - start_date).days + 1
    comp = comparison_window(all_news, current_news, start_date, end_date)
    if filter_mask is not None and len(comp):
        comp = comp[filter_mask(comp)].copy(deep=False)
    comp_days = comp["date"].nunique()
    if comp_days == 0:
        return None
    return (len(comp) / comp_days) * period_days


def decimal_hour(ts):
    return ts.dt.hour + ts.dt.minute / 60.0


def hour_text(hour_value):
    hour_int = int(hour_value)
    minute_int = int(round((hour_value - hour_int) * 60))
    if minute_int == 60:
        hour_int += 1
        minute_int = 0
    return f"{hour_int:02d}:{minute_int:02d}"


def minutes_text(minutes):
    minutes = int(round(abs(minutes)))
    if minutes < 60:
        return f"{minutes} minutes"
    hours = minutes // 60
    remainder = minutes % 60
    if remainder == 0:
        return f"{hours} hour{'s' if hours != 1 else ''}"
    return f"{hours}h {remainder}m"


def longest_date_streak(dates):
    unique_days = sorted(set(dates))
    if not unique_days:
        return 0
    best = 1
    current = 1
    for i in range(1, len(unique_days)):
        if (unique_days[i] - unique_days[i - 1]).days == 1:
            current += 1
            best = max(best, current)
        else:
            current = 1
    return best


def streak_ending_at(dates, end_date):
    unique_days = sorted(set(d for d in dates if d <= end_date))
    if not unique_days or unique_days[-1] != end_date:
        return 0
    streak = 1
    for i in range(len(unique_days) - 1, 0, -1):
        if (unique_days[i] - unique_days[i - 1]).days == 1:
            streak += 1
        else:
            break
    return streak


def daily_species_sets(data):
    if len(data) == 0:
        return {}
    return data.groupby("date")["Com_Name"].apply(lambda x: frozenset(x.dropna().astype(str))).to_dict()


def species_mix_similarity(current_counts, comparison_counts):
    species = sorted(set(current_counts.index).union(set(comparison_counts.index)))
    if not species:
        return 0
    current_vec = np.array([current_counts.get(sp, 0) for sp in species], dtype=float)
    comparison_vec = np.array([comparison_counts.get(sp, 0) for sp in species], dtype=float)
    denom = np.linalg.norm(current_vec) * np.linalg.norm(comparison_vec)
    if denom == 0:
        return 0
    return float(np.dot(current_vec, comparison_vec) / denom)


def add_period_record_insights(all_news, current_news, start_date, end_date, insights):
    if len(all_news) == 0 or len(current_news) == 0:
        return

    period_days = (end_date - start_date).days + 1
    noun = period_noun(period_days)
    current_count = len(current_news)
    current_species = current_news["Com_Name"].nunique()

    all_dates = pd.date_range(all_news["date"].min(), all_news["date"].max(), freq="D").date
    daily_counts = all_news.groupby("date").size().reindex(all_dates, fill_value=0)
    rolling_counts = daily_counts.rolling(period_days, min_periods=period_days).sum().dropna()

    if len(rolling_counts) >= 5:
        max_count = int(rolling_counts.max())
        median_count = float(rolling_counts.median())
        before_current = rolling_counts[rolling_counts.index < end_date]
        if len(before_current) and current_count >= max_count and current_count > 0:
            add_insight(
                insights,
                95,
                "Record",
                f"Busiest {noun} on record",
                f"{current_count:,} detections, ahead of the previous high of {int(before_current.max()):,}.",
                chart={"type": "activity_period", "metric": "detections"},
            )
        elif median_count > 0:
            change = pct_change(current_count, median_count)
            if change is not None and change >= 45 and current_count - median_count >= max(25, median_count * 0.35):
                add_insight(
                    insights,
                    78,
                    "Activity",
                    f"Unusually busy {noun}",
                    f"{current_count:,} detections, {signed_pct_label(change)} vs the typical {noun}.",
                    chart={"type": "activity_period", "metric": "detections"},
                )
            elif change is not None and change <= -45 and median_count - current_count >= max(20, median_count * 0.35):
                add_insight(
                    insights,
                    74,
                    "Activity",
                    f"Quiet {noun}",
                    f"{current_count:,} detections, {signed_pct_label(change)} vs the typical {noun}.",
                    chart={"type": "activity_period", "metric": "detections"},
                )

    if period_days == 1:
        daily_species = all_news.groupby("date")["Com_Name"].nunique().reindex(all_dates, fill_value=0)
        if len(daily_species) >= 5 and current_species >= int(daily_species.max()) and current_species > 0:
            add_insight(
                insights,
                86,
                "Diversity",
                "Highest species count for a day",
                f"{current_species:,} species recorded on {date_label(end_date)}.",
                chart={"type": "species_mix_period"},
            )
        elif len(daily_species) >= 5 and daily_species.median() > 0:
            species_change = pct_change(current_species, daily_species.median())
            if species_change is not None and species_change >= 45:
                add_insight(
                    insights,
                    68,
                    "Diversity",
                    "Species mix was richer than usual",
                    f"{current_species:,} species, {signed_pct_label(species_change)} vs a typical day.",
                    chart={"type": "species_mix_period"},
                )


def add_arrival_insights(all_news, current_news, start_date, end_date, events, insights):
    if len(all_news) == 0 or len(current_news) == 0:
        return

    year = end_date.year
    year_df = all_news[all_news["year"] == year].copy(deep=False)
    if len(year_df) == 0:
        return

    first_seen = (
        year_df.groupby("Com_Name")["timestamp"]
        .min()
        .reset_index(name="First_Seen")
    )
    first_seen["First_Date"] = first_seen["First_Seen"].dt.date
    arrivals = first_seen[
        (first_seen["First_Date"] >= start_date) &
        (first_seen["First_Date"] <= end_date)
    ].copy(deep=False)

    if len(arrivals) == 0:
        return

    prev_firsts = (
        all_news[all_news["year"] < year]
        .groupby(["year", "Com_Name"])["timestamp"]
        .min()
        .reset_index(name="First_Seen")
    )
    if len(prev_firsts):
        prev_firsts["doy"] = prev_firsts["First_Seen"].dt.dayofyear

    candidate_rows = []
    months = set(current_news["month_num"].dropna().astype(int).unique().tolist())
    for _, row in arrivals.iterrows():
        species = row["Com_Name"]
        event_matches = matching_events(species, events, trigger="first_seen_year", months=months)
        if start_date.month == 1 and not event_matches:
            continue

        detail = f"First detected this year on {date_label(row['First_Date'])}."
        timing_shift = None
        if len(prev_firsts):
            species_prev = prev_firsts[prev_firsts["Com_Name"] == species]
            if len(species_prev):
                typical_doy = species_prev["doy"].median()
                typical = doy_label(typical_doy)
                if typical:
                    detail = f"First detected this year on {date_label(row['First_Date'])}; typical first date is around {typical}."
                current_doy = int(row["First_Seen"].dayofyear)
                diff_days = current_doy - typical_doy
                if abs(diff_days) >= 10:
                    timing_shift = int(round(diff_days))

        if timing_shift is not None:
            direction = "later" if timing_shift > 0 else "earlier"
            days = abs(timing_shift)
            if event_matches:
                headline = f"{event_matches[0].get('label', species)} is {days} days {direction} than usual"
            else:
                headline = f"{species} arrived {days} days {direction} than usual"
            priority = 91 if event_matches else 78
        elif event_matches:
            headline = event_matches[0].get("label", f"{species} arrived")
            priority = 88
        else:
            headline = f"{species} first seen this year"
            priority = 62
        candidate_rows.append((priority, headline, detail, species))

    for priority, headline, detail, species in sorted(candidate_rows, reverse=True)[:4]:
        add_insight(
            insights,
            priority,
            "Arrival",
            headline,
            detail,
            species,
            chart={"type": "species_recent", "species": species},
        )


def same_season_window(all_news, current_news, start_date, end_date):
    """Days from the same calendar months as the period (outside the period itself), or None
    if there are fewer than max(7, period length) of them.

    Unlike comparison_window there is no fallback to the whole record: comparing a December
    with an average that includes summer would make every summer visitor look "unusually quiet".
    """
    period_days = (end_date - start_date).days + 1
    months = set(current_news["month_num"].dropna().astype(int).unique().tolist())
    comp = all_news[
        ~((all_news["date"] >= start_date) & (all_news["date"] <= end_date)) &
        (all_news["month_num"].isin(months))
    ]
    if comp["date"].nunique() < max(7, period_days):
        return None
    return comp


def add_species_change_insights(all_news, current_news, start_date, end_date, events, insights):
    """'Activity spiked' / 'unusually quiet' headlines: this period against the same time of year.

    Only made when the same months have enough other recorded days to compare with. Counts are
    per day the recorder ran, so a gap in recording doesn't read as a quiet spell. 'Quiet' needs
    a species that was a regular in the comparison (heard on at least half its days).
    """
    if len(all_news) == 0 or len(current_news) == 0:
        return

    months = set(current_news["month_num"].dropna().astype(int).unique().tolist())
    current_counts = current_news["Com_Name"].value_counts()
    period_days = current_news["date"].nunique()  # days the recorder ran in the period

    comparison = same_season_window(all_news, current_news, start_date, end_date)
    if comparison is None:
        return
    comparison_days = comparison["date"].nunique()

    baseline_counts = comparison["Com_Name"].value_counts()
    baseline_days = comparison.groupby("Com_Name")["date"].nunique()
    species = sorted(set(current_counts.index).union(set(baseline_counts.index)))

    spikes = []
    drops = []
    for sp in species:
        expected = (baseline_counts.get(sp, 0) / comparison_days) * period_days
        current = int(current_counts.get(sp, 0))
        if expected >= 5 and current >= max(expected * 2.5, expected + 10):
            event_matches = matching_events(sp, events, trigger="spike", months=months)
            change = pct_change(current, expected)
            headline = event_matches[0].get("label", f"{sp} activity spiked") if event_matches else f"{sp} activity spiked"
            spikes.append((
                84 if event_matches else 70,
                headline,
                f"{current:,} detections vs about {expected:.0f} expected for this period ({signed_pct_label(change)}).",
                sp,
                {"type": "species_recent", "species": sp},
            ))
        elif (expected >= 10 and current <= expected * 0.35
              and baseline_days.get(sp, 0) >= 0.5 * comparison_days):
            event_matches = matching_events(sp, events, trigger="drop_vs_last_year", months=months)
            change = pct_change(current, expected)
            headline = event_matches[0].get("label", f"{sp} unusually quiet") if event_matches else f"{sp} unusually quiet"
            drops.append((
                82 if event_matches else 68,
                headline,
                f"{current:,} detections vs about {expected:.0f} expected for this period ({signed_pct_label(change)}).",
                sp,
                {"type": "species_recent", "species": sp},
            ))

    for priority, headline, detail, species_name, chart in sorted(spikes, key=lambda row: row[0], reverse=True)[:3]:
        add_insight(insights, priority, "Species", headline, detail, species_name, chart=chart)
    for priority, headline, detail, species_name, chart in sorted(drops, key=lambda row: row[0], reverse=True)[:3]:
        add_insight(insights, priority, "Species", headline, detail, species_name, chart=chart)


def add_event_ytd_insights(all_news, end_date, events, insights):
    if len(all_news) == 0:
        return

    year = end_date.year
    prev_year = year - 1
    year_start = datetime.date(year, 1, 1)
    prev_start = datetime.date(prev_year, 1, 1)

    try:
        prev_end = end_date.replace(year=prev_year)
    except ValueError:
        prev_end = datetime.date(prev_year, 2, 28)

    for event in events:
        if event.get("trigger") != "drop_vs_last_year":
            continue

        current_year = all_news[
            (all_news["date"] >= year_start) &
            (all_news["date"] <= end_date)
        ].copy(deep=False)
        prev_year_df = all_news[
            (all_news["date"] >= prev_start) &
            (all_news["date"] <= prev_end)
        ].copy(deep=False)

        current_count = int(event_species_mask(current_year, event).sum())
        previous_count = int(event_species_mask(prev_year_df, event).sum())
        if previous_count < 20:
            continue

        change = pct_change(current_count, previous_count)
        if change is not None and change <= -55:
            add_insight(
                insights,
                90,
                "Garden year",
                event.get("label", "A regular garden visitor is down"),
                (
                    f"{current_count:,} detections so far in {year}, compared with "
                    f"{previous_count:,} by {date_label(prev_end)} last year ({signed_pct_label(change)})."
                ),
            )


def add_dawn_chorus_insights(all_news, current_news, start_date, end_date, weather_daily, insights):
    if len(all_news) == 0 or len(current_news) == 0:
        return

    period_days = (end_date - start_date).days + 1
    dawn_chart = {"type": "hourly_activity", "highlight_hours": list(range(3, 11))}
    dawn = current_news[(current_news["hour"] >= 3) & (current_news["hour"] <= 10)].copy(deep=False)
    if len(dawn) == 0:
        return

    comp = comparison_window(all_news, current_news, start_date, end_date)
    comp_dawn = comp[(comp["hour"] >= 3) & (comp["hour"] <= 10)].copy(deep=False)
    comp_days = comp["date"].nunique()
    expected = (len(comp_dawn) / comp_days) * period_days if comp_days else None

    if expected is not None and expected >= 5:
        change = pct_change(len(dawn), expected)
        if len(dawn) >= max(expected * 1.8, expected + 15):
            add_insight(
                insights,
                76,
                "Dawn chorus",
                "Dawn chorus was busier than usual",
                f"{len(dawn):,} detections between 03:00 and 10:00, {signed_pct_label(change)} vs expected.",
                chart=dawn_chart,
            )
        elif len(dawn) <= expected * 0.45:
            add_insight(
                insights,
                70,
                "Dawn chorus",
                "Dawn chorus was unusually quiet",
                f"{len(dawn):,} detections between 03:00 and 10:00, {signed_pct_label(change)} vs expected.",
                chart=dawn_chart,
            )

    top_dawn = dawn["Com_Name"].value_counts()
    if len(top_dawn):
        top_species = top_dawn.index[0]
        top_count = int(top_dawn.iloc[0])
        top_share = top_count / len(dawn)
        if top_count >= 10 and top_share >= 0.45:
            add_insight(
                insights,
                73,
                "Dawn chorus",
                f"{top_species} dominated the dawn window",
                f"{top_count:,} of {len(dawn):,} dawn detections ({top_share:.0%}) were {top_species}.",
                top_species,
                chart=dawn_chart,
            )

    if period_days == 1 and len(comp_dawn):
        current_first = decimal_hour(dawn["timestamp"]).min()
        comp_first = comp_dawn.groupby("date")["timestamp"].min()
        if len(comp_first) >= 7:
            typical_first = decimal_hour(comp_first).median()
            diff_minutes = (current_first - typical_first) * 60
            if diff_minutes <= -30:
                add_insight(
                    insights,
                    80,
                    "Dawn chorus",
                    "Dawn chorus started earlier than usual",
                    f"First dawn detection was at {hour_text(current_first)}, {minutes_text(diff_minutes)} earlier than typical.",
                    chart=dawn_chart,
                )
            elif diff_minutes >= 45:
                add_insight(
                    insights,
                    72,
                    "Dawn chorus",
                    "Dawn chorus started later than usual",
                    f"First dawn detection was at {hour_text(current_first)}, {minutes_text(diff_minutes)} later than typical.",
                    chart=dawn_chart,
                )

        if weather_daily is not None and len(weather_daily):
            weather_match = weather_daily[weather_daily["date"] == end_date]
            if len(weather_match) and pd.notna(weather_match.iloc[0].get("sunrise_local")):
                sunrise = weather_match.iloc[0]["sunrise_local"]
                sunrise_hour = sunrise.hour + sunrise.minute / 60.0
                if current_first <= sunrise_hour - 0.5:
                    add_insight(
                        insights,
                        58,
                        "Dawn chorus",
                        "First detection came well before sunrise",
                        f"First dawn detection was at {hour_text(current_first)}; sunrise was around {hour_text(sunrise_hour)}.",
                        chart=dawn_chart,
                    )


def add_expected_arrival_insights(all_news, current_news, start_date, end_date, insights):
    if len(all_news) == 0:
        return

    year = end_date.year
    current_year = all_news[
        (all_news["year"] == year) &
        (all_news["date"] <= end_date)
    ].copy(deep=False)
    previous_years = all_news[all_news["year"] < year].copy(deep=False)
    if len(previous_years) == 0:
        return

    prev_firsts = (
        previous_years.groupby(["year", "Com_Name"])["timestamp"]
        .min()
        .reset_index(name="First_Seen")
    )
    if len(prev_firsts) == 0:
        return

    prev_firsts["doy"] = prev_firsts["First_Seen"].dt.dayofyear
    prev_counts = previous_years["Com_Name"].value_counts()
    current_seen = set(current_year["Com_Name"].dropna().unique())
    current_doy = end_date.timetuple().tm_yday

    expected = (
        prev_firsts.groupby("Com_Name")
        .agg(years_seen=("year", "nunique"), median_doy=("doy", "median"))
        .reset_index()
    )
    expected["prev_count"] = expected["Com_Name"].map(prev_counts).fillna(0)
    expected = expected[
        (expected["years_seen"] >= 2) &
        (expected["prev_count"] >= 10) &
        (expected["median_doy"] <= current_doy - 14) &
        (~expected["Com_Name"].isin(current_seen))
    ].copy(deep=False)

    if len(expected) == 0:
        return

    expected["days_late"] = current_doy - expected["median_doy"]
    expected = expected.sort_values(["years_seen", "days_late", "prev_count"], ascending=False).head(3)
    for _, row in expected.iterrows():
        species = row["Com_Name"]
        add_insight(
            insights,
            67,
            "Seasonal timing",
            f"{species} has not appeared yet this year",
            f"Usually first detected around {doy_label(row['median_doy'])}; currently about {int(row['days_late'])} days later than that.",
            species,
            chart={"type": "species_recent", "species": species},
        )


def add_absence_comeback_insights(all_news, current_news, start_date, end_date, insights):
    if len(all_news) == 0:
        return

    period_days = (end_date - start_date).days + 1
    current_counts = current_news["Com_Name"].value_counts()
    before = all_news[all_news["date"] < start_date].copy(deep=False)

    comebacks = []
    for species, count in current_counts.items():
        species_before = before[before["Com_Name"] == species]
        if len(species_before) == 0:
            continue
        last_before = species_before["date"].max()
        gap_days = (start_date - last_before).days - 1
        if gap_days >= max(7, period_days * 2) and count >= 2:
            comebacks.append((gap_days, int(count), species))

    for gap_days, count, species in sorted(comebacks, reverse=True)[:3]:
        add_insight(
            insights,
            75,
            "Comeback",
            f"{species} returned after a quiet spell",
            f"{count:,} detections after {gap_days} days without a detection.",
            species,
            chart={"type": "species_recent", "species": species},
        )

    lookback_days = max(30, period_days * 3)
    recent_start = start_date - datetime.timedelta(days=lookback_days)
    recent = all_news[(all_news["date"] >= recent_start) & (all_news["date"] < start_date)].copy(deep=False)
    if len(recent) == 0:
        return

    recent_counts = recent["Com_Name"].value_counts()
    absences = []
    for species, recent_count in recent_counts.items():
        if species in current_counts:
            continue
        expected = (recent_count / max(recent["date"].nunique(), 1)) * period_days
        if recent_count >= 15 and expected >= 5:
            absences.append((expected, int(recent_count), species))

    for expected, recent_count, species in sorted(absences, reverse=True)[:3]:
        add_insight(
            insights,
            71,
            "Absence",
            f"No {species} detections in this period",
            f"{recent_count:,} detections in the previous {lookback_days} days, but none in the selected period.",
            species,
            chart={"type": "species_recent", "species": species},
        )


def red_species_typical(all_news, start_date, end_date):
    """(25th, 75th percentile) of how many Red-listed species are heard in a same-length window,
    over every such window on record; None if there are fewer than 5 windows."""
    days = (end_date - start_date).days + 1
    red = all_news[all_news["Conservation"] == "Red"]
    if red.empty:
        return None
    all_dates = pd.date_range(all_news["date"].min(), end_date, freq="D").date
    presence = pd.crosstab(red["date"], red["Com_Name"]).gt(0).reindex(all_dates, fill_value=False).astype(int)
    series = presence.rolling(days, min_periods=days).max().sum(axis=1).iloc[days - 1:]
    if len(series) < 5:
        return None
    return tuple(series.quantile([0.25, 0.75]))


def add_departure_insights(all_news, current_news, start_date, end_date, insights):
    """Summer visitors that have gone quiet for longer than any gap since they arrived."""
    if "UK_Status" not in all_news.columns:
        return
    year = all_news[(all_news["year"] == end_date.year) & (all_news["date"] <= end_date)]
    summer = year[year["UK_Status"] == "Summer visitor"]
    for sp, grp in summer.groupby("Com_Name"):
        days = sorted(set(grp["date"]))
        if len(days) < 10:
            continue
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        silent = (end_date - days[-1]).days
        if 10 <= silent <= 45 and silent > max(gaps):
            add_insight(
                insights,
                70,
                "Comings and goings",
                f"{sp} probably gone for the year",
                f"Last heard {days[-1]:%a %d %b}, {silent} days ago: longer than any gap since it arrived "
                f"(the longest was {max(gaps)} days).",
                species=sp,
                chart={"type": "species_recent", "species": sp},
            )


def add_unusual_week_insights(all_news, current_news, start_date, end_date, insights):
    """The clearest 'busier/quieter than the previous four weeks' results, as headlines."""
    try:
        up = recorder_days(*db_signature)
    except Exception:
        return
    running = set(up.loc[up["status"] == "Recording", "date"].dt.date)
    uw = unusual_this_week(all_news.groupby(["date", "Com_Name"]).size().reset_index(name="n"),
                           running, end_date)
    if uw.empty:
        return
    overall = uw.loc[uw["Species"] == "All birds", "ratio"]
    clear = uw[(uw["Species"] != "All birds") & (uw["evidence"] == "Clear")].copy()
    if clear.empty:
        return
    clear["size"] = np.abs(np.log(clear["ratio"]))
    for r in clear.sort_values("size", ascending=False).head(2).itertuples():
        busier = r.ratio > 1
        add_insight(
            insights,
            66,
            "Comings and goings",
            f"{r.Species} much {'busier' if busier else 'quieter'} than recent weeks",
            f"{ratio_label(r.ratio)} activity in the 7 days to {end_date:%d %b} against the 4 weeks before, "
            f"after allowing for birds overall"
            + (f" ({abs(float(overall.iloc[0]) - 1):.0%} {'busier' if float(overall.iloc[0]) >= 1 else 'quieter'})"
               if len(overall) else "") + ".",
            species=r.Species,
            chart={"type": "species_recent", "species": r.Species},
        )


def tag_conservation(insights):
    """Add '(Red-listed)' / '(Amber-listed)' after the first Red or Amber species named in each headline."""
    cat = species_catalog[species_catalog["Conservation"].isin(["Red", "Amber"])]
    tags = {str(c): str(v) for c, v in zip(cat["Com_Name"], cat["Conservation"])}
    names = sorted(tags, key=len, reverse=True)  # longest first, so "Mistle Thrush" beats "Thrush"
    for insight in insights:
        head = insight["headline"]
        if "-listed" in head:
            continue
        for name in names:
            i = head.find(name)
            if i >= 0:
                end = i + len(name)
                insight["headline"] = f"{head[:end]} ({tags[name]}-listed){head[end:]}"
                break
    return insights


def add_community_mix_insights(all_news, current_news, start_date, end_date, insights):
    if len(current_news) == 0:
        return

    total = len(current_news)
    species_counts = current_news["Com_Name"].value_counts()
    if len(species_counts) == 0:
        return

    top_species = species_counts.index[0]
    top_count = int(species_counts.iloc[0])
    top_share = top_count / total
    if total >= 20 and top_share >= 0.50:
        add_insight(
            insights,
            74,
            "Community mix",
            f"{top_species} dominated the soundscape",
            f"{top_count:,} of {total:,} detections ({top_share:.0%}) were {top_species}.",
            top_species,
            chart={"type": "species_recent", "species": top_species},
        )

    if "Diet" in current_news.columns:
        diet_counts = current_news[current_news["Diet"] != "Unclassified"]["Diet"].value_counts()
        if len(diet_counts):
            top_diet = diet_counts.index[0]
            diet_share = diet_counts.iloc[0] / max(diet_counts.sum(), 1)
            if diet_counts.iloc[0] >= 20 and diet_share >= 0.60:
                add_insight(
                    insights,
                    60,
                    "Community mix",
                    f"{top_diet}s dominated detections",
                    f"{diet_share:.0%} of classified detections were {str(top_diet).lower()} species.",
                )

    if "Conservation" in current_news.columns:
        red = current_news.loc[current_news["Conservation"] == "Red", "Com_Name"].value_counts()
        if len(red):
            names = [str(n) for n in red.index]
            listed = f"{', '.join(names[:4])}{' and others' if len(names) > 4 else ''}"
            typical = red_species_typical(all_news, start_date, end_date)
            if typical and (len(red) > typical[1] or len(red) < typical[0]):
                more = len(red) > typical[1]
                span = "day" if start_date == end_date else f"{(end_date - start_date).days + 1}-day period"
                add_insight(
                    insights,
                    74,
                    "Community mix",
                    f"{'More' if more else 'Fewer'} Red-listed species than usual",
                    f"{len(red)} Red-listed species heard, against a typical {typical[0]:.0f}–{typical[1]:.0f} "
                    f"for a {span} here: {listed}.",
                    chart={"type": "red_species"},
                )
            else:
                add_insight(
                    insights,
                    55,
                    "Community mix",
                    f"{len(red)} Red-listed species heard" if len(red) > 1 else "A Red-listed species was heard",
                    f"Birds of the highest UK conservation concern (BoCC5): {listed}.",
                )

    # Diet mix against the same weeks a year earlier (needs a year of data; like-for-like, so the
    # change of season doesn't masquerade as a shift).
    if "Diet" in current_news.columns:
        ly_start, ly_end = start_date - datetime.timedelta(days=364), end_date - datetime.timedelta(days=364)
        last_year = all_news[(all_news["date"] >= ly_start) & (all_news["date"] <= ly_end)]
        span_days = (end_date - start_date).days + 1
        if last_year["date"].nunique() >= max(3, span_days // 2) and len(last_year) >= 100:
            now_share = current_news.loc[current_news["Diet"] != "Unclassified", "Diet"].value_counts(normalize=True)
            then_share = last_year.loc[last_year["Diet"] != "Unclassified", "Diet"].value_counts(normalize=True)
            change = now_share.subtract(then_share, fill_value=0)
            if len(change) and change.abs().max() >= 0.15:
                grp = str(change.abs().idxmax())
                add_insight(
                    insights,
                    58,
                    "Community mix",
                    f"{grp}s made up {now_share.get(grp, 0):.0%} of detections",
                    f"{'Up' if change[grp] > 0 else 'Down'} from {then_share.get(grp, 0):.0%} in the same weeks "
                    f"last year (AVONET diet groups).",
                )

    historical = all_news[
        ~((all_news["date"] >= start_date) & (all_news["date"] <= end_date))
    ].copy(deep=False)
    if total >= 25 and len(historical):
        current_season = news_season_from_month(end_date.month)
        current_counts = current_news["Com_Name"].value_counts()
        season_scores = []
        for season in ["Spring", "Summer", "Autumn", "Winter"]:
            season_data = historical[historical["month_num"].apply(news_season_from_month) == season]
            if season_data["date"].nunique() < 7:
                continue
            score = species_mix_similarity(current_counts, season_data["Com_Name"].value_counts())
            season_scores.append((score, season))

        if len(season_scores) >= 2:
            season_scores = sorted(season_scores, reverse=True)
            best_score, best_season = season_scores[0]
            current_score = next((score for score, season in season_scores if season == current_season), 0)
            if best_season != current_season and best_score >= 0.55 and best_score >= current_score + 0.12:
                add_insight(
                    insights,
                    59,
                    "Community mix",
                    f"Species mix looked more like {best_season.lower()}",
                    f"The current species mix matched historic {best_season.lower()} patterns more closely than {current_season.lower()}.",
                )

    period_days = (end_date - start_date).days + 1
    all_dates = pd.date_range(all_news["date"].min(), all_news["date"].max(), freq="D").date
    species_by_date = all_news.groupby("date")["Com_Name"].apply(lambda x: set(x.dropna())).to_dict()
    rolling_species = []
    for idx, day in enumerate(all_dates):
        if idx + 1 < period_days:
            continue
        window_species = set()
        for window_day in all_dates[idx + 1 - period_days:idx + 1]:
            window_species.update(species_by_date.get(window_day, set()))
        rolling_species.append({"date": day, "species_count": len(window_species)})

    rolling_df = pd.DataFrame(rolling_species)
    if len(rolling_df) >= 5:
        current_species = current_news["Com_Name"].nunique()
        before_current = rolling_df[rolling_df["date"] < end_date]
        median_species = rolling_df["species_count"].median()
        if len(before_current) and current_species >= before_current["species_count"].max() and current_species > 0:
            add_insight(
                insights,
                83,
                "Community mix",
                f"Richest species mix for a {period_noun(period_days)}",
                f"{current_species:,} species detected in the selected period.",
                chart={"type": "species_mix_period"},
            )
        elif median_species > 0:
            change = pct_change(current_species, median_species)
            if change is not None and change <= -35:
                add_insight(
                    insights,
                    65,
                    "Community mix",
                    "Species mix was narrower than usual",
                    f"{current_species:,} species, {signed_pct_label(change)} vs the typical {period_noun(period_days)}.",
                    chart={"type": "species_mix_period"},
                )


def add_time_of_day_insights(all_news, current_news, start_date, end_date, insights):
    if len(current_news) == 0:
        return

    period_days = (end_date - start_date).days + 1
    total = len(current_news)
    early_count = len(current_news[current_news["hour"] < 7])
    if total >= 20 and early_count / total >= 0.50:
        add_insight(
            insights,
            68,
            "Time of day",
            "Most activity happened before 7am",
            f"{early_count:,} of {total:,} detections ({early_count / total:.0%}) were before 07:00.",
            chart={"type": "hourly_activity", "highlight_hours": list(range(0, 7))},
        )

    hour_counts = current_news["hour"].value_counts()
    if len(hour_counts):
        peak_hour = int(hour_counts.index[0])
        peak_count = int(hour_counts.iloc[0])
        peak_share = peak_count / total
        if total >= 25 and peak_share >= 0.35:
            add_insight(
                insights,
                69,
                "Time of day",
                "Activity concentrated into one noisy hour",
                f"{peak_count:,} detections ({peak_share:.0%}) came during {peak_hour:02d}:00-{(peak_hour + 1) % 24:02d}:00.",
                chart={"type": "hourly_activity", "highlight_hours": [peak_hour]},
            )

    comp = comparison_window(all_news, current_news, start_date, end_date)
    comp_days = comp["date"].nunique()
    if comp_days == 0:
        return

    for label, mask_fn, priority, highlight_hours in [
        ("evening", lambda data: (data["hour"] >= 17) & (data["hour"] < 22), 66, list(range(17, 22))),
        ("night", lambda data: (data["hour"] >= 22) | (data["hour"] < 5), 64, [22, 23, 0, 1, 2, 3, 4]),
    ]:
        current_count = int(mask_fn(current_news).sum())
        expected = (int(mask_fn(comp).sum()) / comp_days) * period_days
        if expected >= 5 and current_count >= max(expected * 2.0, expected + 10):
            add_insight(
                insights,
                priority,
                "Time of day",
                f"Unusual {label} activity",
                f"{current_count:,} {label} detections vs about {expected:.0f} expected.",
                chart={"type": "hourly_activity", "highlight_hours": highlight_hours},
            )


def add_weather_insights(all_news, current_news, start_date, end_date, weather_daily, insights):
    if weather_daily is None or len(weather_daily) == 0 or len(current_news) == 0:
        return

    period_days = (end_date - start_date).days + 1
    typical = expected_count_for_period(all_news, current_news, start_date, end_date)
    current_total = len(current_news)
    rain_total = weather_daily["precip_sum"].sum()
    peak_wind = weather_daily["wind_max"].max()

    if typical is not None and typical > 0:
        activity_change = pct_change(current_total, typical)
        if rain_total >= max(5.0, period_days * 1.5) and current_total >= typical * 1.25:
            add_insight(
                insights,
                67,
                "Weather",
                "Rain did not dampen activity",
                f"{rain_total:.1f} mm of rain, but detections were {signed_pct_label(activity_change)} vs expected.",
                chart={"type": "weather_activity", "weather_metric": "precip_sum"},
            )
        if peak_wind >= 35 and current_total <= typical * 0.75:
            add_insight(
                insights,
                67,
                "Weather",
                "Strong wind coincided with quieter activity",
                f"Peak wind was {peak_wind:.1f} km/h and detections were {signed_pct_label(activity_change)} vs expected.",
                chart={"type": "weather_activity", "weather_metric": "wind_max"},
            )

    if period_days >= 3:
        daily_activity = (
            current_news.groupby("date")
            .agg(det_count=("Com_Name", "size"), species_count=("Com_Name", "nunique"))
            .reset_index()
        )
        merged = daily_activity.merge(weather_daily, on="date", how="inner")
        if len(merged) >= 3:
            warmest = merged.loc[merged["temp_max"].idxmax()]
            if warmest["species_count"] == merged["species_count"].max() and warmest["species_count"] >= merged["species_count"].median() + 2:
                add_insight(
                    insights,
                    61,
                    "Weather",
                    "Warmest day had the richest species mix",
                    f"{date_label(warmest['date'])}: {warmest['temp_max']:.1f}C max and {int(warmest['species_count'])} species.",
                    chart={"type": "weather_activity", "weather_metric": "temp_max"},
                )
            wettest = merged.loc[merged["precip_sum"].idxmax()]
            if wettest["precip_sum"] >= 3 and wettest["det_count"] <= merged["det_count"].median() * 0.6:
                add_insight(
                    insights,
                    58,
                    "Weather",
                    "Wettest day was one of the quietest",
                    f"{date_label(wettest['date'])}: {wettest['precip_sum']:.1f} mm rain and {int(wettest['det_count'])} detections.",
                    chart={"type": "weather_activity", "weather_metric": "precip_sum"},
                )


def add_record_streak_insights(all_news, current_news, start_date, end_date, insights):
    if len(all_news) == 0 or len(current_news) == 0:
        return

    current_species = set(current_news["Com_Name"].dropna().unique())
    streaks = []
    for species in current_species:
        species_dates = all_news[all_news["Com_Name"] == species]["date"].tolist()
        current_streak = streak_ending_at(species_dates, end_date)
        best_streak = longest_date_streak(species_dates)
        if current_streak >= 7 and current_streak >= best_streak:
            streaks.append((current_streak, species, True))
        elif current_streak >= 14:
            streaks.append((current_streak, species, False))

    for current_streak, species, is_record in sorted(streaks, reverse=True)[:3]:
        headline = f"Longest detection streak for {species}" if is_record else f"{species} streak continues"
        detail = f"Detected on {current_streak} consecutive days up to {date_label(end_date)}."
        add_insight(
            insights,
            79 if is_record else 66,
            "Record",
            headline,
            detail,
            species,
            chart={"type": "species_recent", "species": species},
        )

    if "Confidence" in current_news.columns and current_news["Confidence"].notna().any():
        period_days = (end_date - start_date).days + 1
        comp = comparison_window(all_news.dropna(subset=["Confidence"]), current_news, start_date, end_date)
        if len(comp) and comp["Confidence"].notna().any():
            current_conf = current_news["Confidence"].mean()
            comp_conf = comp["Confidence"].mean()
            if current_conf >= 0.85 and current_conf >= comp_conf + 0.08 and len(current_news) >= 10:
                add_insight(
                    insights,
                    57,
                    "Record",
                    "High-confidence detection period",
                    f"Average confidence was {current_conf:.2f}, above the comparison average of {comp_conf:.2f}.",
                )

        if period_days == 1:
            current_species_set = set(current_news["Com_Name"].dropna().astype(str).value_counts().head(3).index)
            if len(current_species_set) >= 3:
                previous_sets = daily_species_sets(all_news[all_news["date"] < start_date])
                seen_before = any(current_species_set.issubset(species_set) for species_set in previous_sets.values())
                if not seen_before:
                    add_insight(
                        insights,
                        55,
                        "Record",
                        "New top-three species combination",
                        "The three most-recorded species for this day had not previously been detected together on a single day.",
                    )


def add_data_quality_insights(all_news, current_news, start_date, end_date, insights):
    if len(current_news) == 0:
        return

    if "UK_Status" in current_news.columns:
        review_rows = current_news[current_news["UK_Status"] == "Review Recording"]
        if len(review_rows) >= 5:
            missing = review_rows["Com_Name"].value_counts().index.tolist()
            add_insight(
                insights,
                60,
                "Data quality",
                "Some species need a UK status",
                f"{len(review_rows):,} detections this period are of species not yet in the status list: "
                f"{', '.join(missing[:3])}{' and others' if len(missing) > 3 else ''}.",
            )


    if "Confidence" in current_news.columns and current_news["Confidence"].notna().any():
        period_days = (end_date - start_date).days + 1
        low_conf = current_news[current_news["Confidence"] <= 0.70]
        low_rate = len(low_conf) / max(len(current_news), 1)
        comp = comparison_window(all_news.dropna(subset=["Confidence"]), current_news, start_date, end_date)
        comp_low_rate = (comp["Confidence"] <= 0.70).mean() if len(comp) else 0
        if len(low_conf) >= 10 and low_rate >= max(0.20, comp_low_rate * 2):
            add_insight(
                insights,
                78,
                "Data quality",
                "Low-confidence detections spiked",
                f"{len(low_conf):,} low-confidence detections ({low_rate:.0%}) vs a comparison rate of {comp_low_rate:.0%}.",
            )


def add_garden_event_watch_insights(all_news, current_news, end_date, events, insights):
    if len(all_news) == 0:
        return

    year = end_date.year
    month = end_date.month
    year_df = all_news[
        (all_news["year"] == year) &
        (all_news["date"] <= end_date)
    ].copy(deep=False)
    for event in events:
        event_months = set(event.get("months", []))
        if event_months and month not in event_months:
            continue

        if event.get("trigger") == "first_seen_year":
            seen_this_year = int(event_species_mask(year_df, event).sum()) > 0
            if not seen_this_year:
                add_insight(
                    insights,
                    52,
                    "Garden year",
                    f"{event.get('label', 'Arrival window')} window is open",
                    "No matching detections yet this year, but this is the usual seasonal window.",
                )
        elif event.get("trigger") == "spike" and len(current_news):
            current_count = int(event_species_mask(current_news, event).sum())
            if current_count >= 5:
                add_insight(
                    insights,
                    50,
                    "Garden year",
                    f"{event.get('label', 'Garden event')} is active",
                    f"{current_count:,} matching detections in the selected period.",
                )


def build_news_insights(all_data, period_data, start_date, end_date, events, weather_daily=None):
    all_news = prepare_news_df(all_data)
    current_news = prepare_news_df(period_data)
    insights = []

    if start_date is None or end_date is None:
        return insights
    if len(current_news) == 0:
        return insights

    add_period_record_insights(all_news, current_news, start_date, end_date, insights)
    add_arrival_insights(all_news, current_news, start_date, end_date, events, insights)
    add_expected_arrival_insights(all_news, current_news, start_date, end_date, insights)
    add_species_change_insights(all_news, current_news, start_date, end_date, events, insights)
    add_event_ytd_insights(all_news, end_date, events, insights)
    add_dawn_chorus_insights(all_news, current_news, start_date, end_date, weather_daily, insights)
    add_absence_comeback_insights(all_news, current_news, start_date, end_date, insights)
    add_community_mix_insights(all_news, current_news, start_date, end_date, insights)
    add_time_of_day_insights(all_news, current_news, start_date, end_date, insights)
    add_weather_insights(all_news, current_news, start_date, end_date, weather_daily, insights)
    add_record_streak_insights(all_news, current_news, start_date, end_date, insights)
    add_data_quality_insights(all_news, current_news, start_date, end_date, insights)
    add_garden_event_watch_insights(all_news, current_news, end_date, events, insights)
    add_departure_insights(all_news, current_news, start_date, end_date, insights)
    add_unusual_week_insights(all_news, current_news, start_date, end_date, insights)
    tag_conservation(insights)

    seen = set()
    deduped = []
    for insight in sorted(insights, key=lambda x: x["priority"], reverse=True):
        key = insight_key(insight)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(insight)
    return deduped


def select_visible_news_insights(news_insights, limit=VISIBLE_HEADLINE_LIMIT):
    if len(news_insights) <= limit:
        return news_insights

    selected = news_insights[:limit]

    for candidate in news_insights[limit:]:
        category = candidate["category"]
        visible_categories = {insight["category"] for insight in selected}
        if category in visible_categories:
            continue

        category_counts = pd.Series([insight["category"] for insight in selected]).value_counts().to_dict()
        replace_idx = None
        for idx in range(len(selected) - 1, -1, -1):
            selected_category = selected[idx]["category"]
            if category_counts.get(selected_category, 0) > 1:
                replace_idx = idx
                break

        if replace_idx is None:
            selected.append(candidate)
        else:
            selected[replace_idx] = candidate

    selected = sorted(selected, key=lambda insight: news_insights.index(insight))
    return selected


# ---- Headline visuals ----
# Each headline gets a small chart that shows exactly what it claims (or none).
# Colours: gold = the period the headline is about, grey = other days for context,
# teal band = the typical range. Robin/grey validated 2026-12; earlier gold/grey ΔE 16.5 normal, 16.0 deutan;
# gold >= 3:1 on white; the softer grey is context only and the gold mark is
# always direct-labelled, with hover on every mark.
NEWS_NOW = "#D2603A"      # robin: "this period" highlight
NEWS_OTHER = "#a3a196"
NEWS_BAND = "rgba(46,125,140,0.14)"
NEWS_TYPICAL = "#2E7D8C"
NEWS_SUN = "#c47a5a"
NEWS_MINI_HEIGHT = 170


def mini_layout(fig, height=NEWS_MINI_HEIGHT):
    """Compact, recessive styling for headline charts."""
    fig = style_fig(fig)
    fig.update_layout(
        height=height, margin=dict(l=40, r=12, t=10, b=28), showlegend=False,
        font=dict(size=11), bargap=0.18, plot_bgcolor="rgba(255,253,248,0.65)",
    )
    fig.update_xaxes(showgrid=False, tickfont=dict(size=10), title_text="")
    fig.update_yaxes(tickfont=dict(size=10), title_font=dict(size=10), nticks=4, rangemode="tozero")
    return fig


def add_typical_band(fig, low, high, median, label="typical"):
    fig.add_hrect(y0=low, y1=high, fillcolor=NEWS_BAND, line_width=0, layer="below")
    fig.add_hline(y=median, line=dict(color=NEWS_TYPICAL, width=1.5, dash="dot"),
                  annotation_text=label, annotation_position="top left",
                  annotation_font=dict(size=10, color=NEWS_TYPICAL))


def clock_text(hours):
    total = int(round(hours * 60))
    return f"{total // 60:02d}:{total % 60:02d}"


def daily_series(all_news, end_date, value="detections", hours=None):
    """Per-day values from the first recorded day to end_date, zero-filled."""
    data = all_news if hours is None else all_news[all_news["hour"].isin(hours)]
    dates = pd.date_range(all_news["date"].min(), end_date, freq="D").date
    if value == "species":
        return data.groupby("date")["Com_Name"].nunique().reindex(dates, fill_value=0)
    return data.groupby("date").size().reindex(dates, fill_value=0)


def mini_period_chart(all_news, start_date, end_date, value="detections", hours=None):
    """Recent days (or N-day totals) with the headline's period against its typical range.

    Uses the same baseline as the "vs the typical day/N-day period" headlines:
    every same-length window on record.
    """
    days = (end_date - start_date).days + 1
    if value == "species" and days > 1:
        data = all_news if hours is None else all_news[all_news["hour"].isin(hours)]
        all_dates = pd.date_range(all_news["date"].min(), end_date, freq="D").date
        presence = pd.crosstab(data["date"], data["Com_Name"]).gt(0).reindex(all_dates, fill_value=False).astype(int)
        series = presence.rolling(days, min_periods=days).max().sum(axis=1).where(
            presence.rolling(days, min_periods=days).count().iloc[:, 0].eq(days))
    else:
        series = daily_series(all_news, end_date, value, hours).rolling(days, min_periods=days).sum()
    series = series.dropna()
    if len(series) < 5:
        return None
    low, med, high = series.quantile([0.25, 0.5, 0.75])
    shown = series[series.index >= end_date - datetime.timedelta(days=59)]
    colors = [NEWS_NOW if d == end_date else NEWS_OTHER for d in shown.index]
    noun = "species" if value == "species" else "detections"
    span = "" if days == 1 else f" in the {days} days to"
    fig = go.Figure(go.Bar(
        x=list(shown.index), y=shown.values, marker_color=colors, marker_line_width=0,
        hovertemplate=f"%{{y:,.0f}} {noun}{span} %{{x|%d %b}}<extra></extra>",
    ))
    add_typical_band(fig, low, high, med)
    now = float(shown.iloc[-1])
    fig.add_annotation(x=end_date, y=now, text=f"<b>{now:,.0f}</b>", showarrow=False, yshift=9,
                       font=dict(size=11, color=NEWS_NOW))
    fig.update_yaxes(title_text=noun if days == 1 else f"{noun} / {days} days")
    return mini_layout(fig), ("Orange: this period · teal band: the typical middle half of "
                              + ("days" if days == 1 else f"{days}-day periods") + " on record")


def mini_species_season(all_news, species, start_date, end_date, category):
    """That species' detections per day across the whole record, with the period highlighted."""
    sp = all_news[all_news["Com_Name"] == species]
    dates = pd.date_range(all_news["date"].min(), end_date, freq="D").date
    counts = sp.groupby("date").size().reindex(dates, fill_value=0)
    in_period = [(start_date <= d <= end_date) for d in counts.index]
    fig = go.Figure(go.Bar(
        x=list(counts.index), y=counts.values,
        marker_color=[NEWS_NOW if p else NEWS_OTHER for p in in_period], marker_line_width=0,
        hovertemplate=f"{html.escape(species)}: %{{y:,}} on %{{x|%a %d %b}}<extra></extra>",
    ))
    peak = max(int(counts.max()), 1)
    before = sp[sp["date"] < start_date]["date"]
    if category == "Comeback" and len(before):
        last = before.max()
        gap = (start_date - last).days - 1
        if gap > 0:
            fig.add_vrect(x0=last + datetime.timedelta(days=1), x1=start_date - datetime.timedelta(days=1),
                          fillcolor="rgba(150,112,31,0.10)", line_width=0, layer="below")
            fig.add_annotation(x=last + datetime.timedelta(days=gap // 2 + 1), y=peak * 0.85,
                               text=f"{gap} days silent", showarrow=False,
                               font=dict(size=11, color=NEWS_NOW))
    if category == "Absence":
        fig.add_vrect(x0=start_date - datetime.timedelta(hours=12), x1=end_date + datetime.timedelta(hours=12),
                      fillcolor="rgba(150,112,31,0.18)", line_width=0, layer="below",
                      annotation_text="none", annotation_position="top left",
                      annotation_font=dict(size=10, color=NEWS_NOW))
    period_total = int(counts[[p for p in in_period]].sum()) if any(in_period) else 0
    if period_total and category != "Absence":
        fig.add_annotation(x=end_date, y=float(counts.iloc[-1]), text=f"<b>{period_total:,}</b>",
                           showarrow=False, yshift=9, font=dict(size=11, color=NEWS_NOW))
    fig.update_yaxes(title_text="per day")
    fig.update_layout(bargap=0.05)
    return mini_layout(fig), f"{species} per day since recording began · orange: this period"


def mini_species_recent(all_news, current_news, species, start_date, end_date):
    """A species' last 60 days against its typical day for this time of year.

    Matches the "activity spiked / unusually quiet" headlines: the band is the species' count on
    each recorded day of the same months (same_season_window), the days the headline compares with.
    """
    sp = all_news[all_news["Com_Name"] == species]
    dates = pd.date_range(all_news["date"].min(), end_date, freq="D").date
    counts = sp.groupby("date").size().reindex(dates, fill_value=0)
    comp = same_season_window(all_news, current_news, start_date, end_date)
    if comp is None:
        return None
    comp_days = sorted(comp["date"].unique())
    typical = counts.reindex(comp_days, fill_value=0)
    low, med, high = typical.quantile([0.25, 0.5, 0.75])
    shown = counts[counts.index >= end_date - datetime.timedelta(days=59)]
    in_period = [(start_date <= d <= end_date) for d in shown.index]
    fig = go.Figure(go.Bar(
        x=list(shown.index), y=shown.values, marker_line_width=0,
        marker_color=[NEWS_NOW if p else NEWS_OTHER for p in in_period],
        hovertemplate=f"{html.escape(species)}: %{{y:,}} on %{{x|%a %d %b}}<extra></extra>",
    ))
    add_typical_band(fig, low, high, med)
    fig.add_annotation(x=end_date, y=float(shown.iloc[-1]), text=f"<b>{int(shown.iloc[-1]):,}</b>",
                       showarrow=False, yshift=9, font=dict(size=11, color=NEWS_NOW))
    fig.update_yaxes(title_text="per day")
    return mini_layout(fig), (f"{species}, last 60 days · teal band: its typical day "
                              "for the time of year · orange: this period")


def mini_first_song(all_news, current_news, start_date, end_date):
    """First dawn detection (03:00–10:00) each morning, as the dawn chorus headlines measure it."""
    dawn_hours = range(3, 11)
    comp = comparison_window(all_news, current_news, start_date, end_date)
    comp = comp[comp["hour"].isin(dawn_hours)]
    cur = current_news[current_news["hour"].isin(dawn_hours)]
    if comp.empty or cur.empty:
        return None
    firsts = decimal_hour(comp.groupby("date")["timestamp"].min())
    today = float(decimal_hour(cur["timestamp"]).min())
    low, med, high = firsts.quantile([0.25, 0.5, 0.75])
    fig = go.Figure(go.Scatter(
        x=list(firsts.index), y=firsts.values, mode="markers",
        marker=dict(size=7, color=NEWS_OTHER, line=dict(width=1, color="#ffffff")),
        customdata=[clock_text(v) for v in firsts.values],
        hovertemplate="%{x|%d %b}: first song %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=[end_date], y=[today], mode="markers+text", text=[f"<b>{clock_text(today)}</b>"],
        textposition="middle right", textfont=dict(size=11, color=NEWS_NOW),
        marker=dict(size=12, color=NEWS_NOW, line=dict(width=2, color="#ffffff")),
        hovertemplate=f"{end_date:%d %b}: first song {clock_text(today)}<extra></extra>",
    ))
    add_typical_band(fig, low, high, med, label=f"typical {clock_text(med)}")
    if {"Lat", "Lon"}.issubset(all_news.columns):
        sun = sun_times_for(all_news)  # whole record: one cached weather request for every date
        if sun is not None:
            sun = sun[sun["date"].isin(set(firsts.index) | {end_date})].sort_values("date")
            fig.add_trace(go.Scatter(
                x=list(sun["date"]), y=sun["sunrise_local"].dt.hour + sun["sunrise_local"].dt.minute / 60,
                mode="lines", line=dict(color=NEWS_SUN, width=1.5, dash="dash"),
                hovertemplate="sunrise %{x|%d %b}<extra></extra>",
            ))
            last = sun.iloc[-1]["sunrise_local"]
            fig.add_annotation(x=sun.iloc[0]["date"], y=last.hour + last.minute / 60, text="sunrise",
                               showarrow=False, yshift=-9, xanchor="left", font=dict(size=10, color=NEWS_SUN))
    ys = list(firsts.values) + [today]
    sun_trace = [t for t in fig.data if t.mode == "lines"]
    if sun_trace:
        ys += [float(v) for v in sun_trace[0].y]  # keep the sunrise line in view
    lo, hi = min(ys) - 0.3, max(ys) + 0.3
    step = 1 if hi - lo > 2.5 else 0.5  # hourly labels on wide ranges, half-hourly on narrow ones
    ticks = [t * step for t in range(int(lo / step), int(hi / step) + 2) if lo <= t * step <= hi]
    fig.update_yaxes(range=[lo, hi], tickvals=ticks, ticktext=[clock_text(t) for t in ticks],
                     rangemode="normal", title_text="first song")
    fig.update_xaxes(range=[min(firsts.index) - datetime.timedelta(days=1), end_date + datetime.timedelta(days=4)])
    return mini_layout(fig), "Each dot is a morning's first song this month · orange: this morning"


def mini_hourly(all_news, current_news, start_date, end_date, highlight_hours):
    """Detections per hour (per day) for the period, with the hours the headline means highlighted."""
    days = (end_date - start_date).days + 1
    hours = list(range(24))
    now = current_news.groupby("hour").size().reindex(hours, fill_value=0) / days
    comp = comparison_window(all_news, current_news, start_date, end_date)
    comp_days = max(comp["date"].nunique(), 1)
    typical = comp.groupby("hour").size().reindex(hours, fill_value=0) / comp_days
    highlight = set(highlight_hours or [])
    fig = go.Figure(go.Bar(
        x=hours, y=now.values, marker_color=[NEWS_NOW if h in highlight else NEWS_OTHER for h in hours],
        marker_line_width=0, hovertemplate="%{x}:00 — %{y:,.0f} per day<extra></extra>",
    ))
    fig.add_trace(go.Scatter(x=hours, y=typical.values, mode="lines",
                             line=dict(color=NEWS_TYPICAL, width=2, shape="spline"),
                             hovertemplate="%{x}:00 — typical %{y:,.0f}<extra></extra>"))
    fig.add_annotation(x=hours[int(typical.values.argmax())], y=float(typical.max()), text="typical",
                       showarrow=False, yshift=9, font=dict(size=10, color=NEWS_TYPICAL))
    fig.update_xaxes(tickvals=list(range(0, 24, 3)), ticktext=[f"{h:02d}" for h in range(0, 24, 3)],
                     range=[-0.5, 23.5])
    fig.update_yaxes(title_text="per day")
    return mini_layout(fig), "Bars: this period, by hour · line: typical for the time of year"


def mini_weather(all_news, current_news, start_date, end_date, metric, measure):
    """Average activity on days grouped by weather, with the period's band highlighted."""
    if not {"Lat", "Lon"}.issubset(all_news.columns) or all_news["Lat"].isna().all():
        return None
    # Whole record in one request, so moving between dates reuses the cached weather.
    _, weather = fetch_weather(float(all_news["Lat"].mode().iloc[0]), float(all_news["Lon"].mode().iloc[0]),
                               str(all_news["date"].min()), str(all_news["date"].max()))
    if weather is None or metric not in weather.columns:
        return None
    per_day = (all_news.groupby("date")["Com_Name"].nunique() if measure == "species"
               else all_news.groupby("date").size()).rename("value")
    days = weather[["date", metric]].merge(per_day, left_on="date", right_index=True, how="inner")
    bands = {
        "precip_sum": ([-0.1, 1, 5, 1e9], ["Dry (<1 mm)", "Showers (1–5)", "Wet (5+ mm)"]),
        "wind_max": ([-0.1, 10, 20, 30, 1e9], ["Calm", "Light", "Moderate", "Strong (30+)"]),
        "temp_max": ([-50, 5, 10, 15, 20, 25, 60], ["<5°", "5–10°", "10–15°", "15–20°", "20–25°", "25°+"]),
    }
    edges, labels = bands.get(metric, bands["temp_max"])
    days["band"] = pd.cut(days[metric], bins=edges, labels=labels)
    avg = days.groupby("band", observed=False)["value"].mean().reindex(labels)
    period_days = days[(days["date"] >= start_date) & (days["date"] <= end_date)]
    now_bands = set(period_days["band"].dropna().astype(str))
    fig = go.Figure(go.Bar(
        x=labels, y=avg.values, marker_color=[NEWS_NOW if b in now_bands else NEWS_OTHER for b in labels],
        marker_line_width=0, customdata=days.groupby("band", observed=False).size().reindex(labels).values,
        hovertemplate="%{x}: %{y:,.0f} a day on average (%{customdata} days)<extra></extra>",
    ))
    if len(period_days):
        now_value = float(period_days["value"].mean())
        now_band = str(period_days["band"].mode().iloc[0]) if period_days["band"].notna().any() else None
        if now_band:
            fig.add_trace(go.Scatter(x=[now_band], y=[now_value], mode="markers+text",
                                     text=[f"<b>{now_value:,.0f}</b>"], textposition="middle right",
                                     textfont=dict(size=11, color=NEWS_NOW),
                                     marker=dict(symbol="diamond", size=11, color="#ffffff",
                                                 line=dict(width=2, color=NEWS_NOW)),
                                     hovertemplate="this period: %{y:,.0f} a day<extra></extra>"))
    noun = "species" if measure == "species" else "detections"
    fig.update_yaxes(title_text=f"{noun} / day")
    return mini_layout(fig), f"Average {noun} a day by weather · orange: this period's conditions (◇ actual)"


def mini_share(current_news, column, top=5):
    """Share of the period's detections for the leading groups, leader highlighted."""
    values = current_news[column].astype(str)
    if column == "Diet":  # the diet headline is worked out over classified species only
        values = values[values != "Unclassified"]
    share = values.value_counts(normalize=True).head(top)[::-1]
    if share.empty:
        return None
    fig = go.Figure(go.Bar(
        y=list(share.index), x=share.values, orientation="h", marker_line_width=0,
        marker_color=[NEWS_NOW if i == len(share) - 1 else NEWS_OTHER for i in range(len(share))],
        text=[f"{v:.0%}" for v in share.values], textposition="outside", textfont=dict(size=10),
        hovertemplate="%{y}: %{x:.0%} of detections<extra></extra>",
    ))
    fig.update_xaxes(showticklabels=False, range=[0, float(share.max()) * 1.25])
    fig = mini_layout(fig, height=max(130, 26 * len(share) + 40))
    fig.update_layout(margin=dict(l=8, r=12, t=6, b=8), bargap=0.3)
    # Label every bar (the compact layout otherwise thins category labels out).
    fig.update_yaxes(automargin=True, rangemode="normal", tickmode="array",
                     tickvals=list(share.index), ticktext=list(share.index))
    return fig, "Share of this period's detections"


def news_visual(insight, all_news, current_news, start_date, end_date):
    """Pick the visual that shows what this headline claims, or None for text-only."""
    category, headline = insight["category"], insight["headline"]
    chart = insight.get("chart") or {}
    kind = chart.get("type")
    if category == "Dawn chorus":
        if headline.startswith(("Dawn chorus started", "First detection came")):
            return mini_first_song(all_news, current_news, start_date, end_date)
        if "dominated the dawn" in headline:
            return mini_share(current_news[current_news["hour"].between(3, 10)], "Com_Name")
        return mini_period_chart(all_news, start_date, end_date, "detections", hours=range(3, 11))
    if category == "Community mix" and "dominated detections" in headline:
        return mini_share(current_news, "Diet")
    if category == "Community mix" and "dominated the soundscape" in headline:
        return mini_share(current_news, "Com_Name")
    if kind == "red_species":
        return mini_period_chart(all_news[all_news["Conservation"] == "Red"], start_date, end_date, "species")
    if kind == "species_recent" and chart.get("species"):
        if category == "Species":  # activity spiked / unusually quiet: compare with its typical day
            return mini_species_recent(all_news, current_news, chart["species"], start_date, end_date)
        return mini_species_season(all_news, chart["species"], start_date, end_date, category)
    if kind == "activity_period":
        return mini_period_chart(all_news, start_date, end_date, "detections")
    if kind == "species_mix_period":
        return mini_period_chart(all_news, start_date, end_date, "species")
    if kind == "hourly_activity":
        return mini_hourly(all_news, current_news, start_date, end_date, chart.get("highlight_hours"))
    if kind == "weather_activity":
        measure = "species" if "species" in headline.lower() else "detections"
        return mini_weather(all_news, current_news, start_date, end_date, chart.get("weather_metric"), measure)
    return None


def insight_stat(insight):
    """The headline's key number in a few characters (e.g. "−48%", "73 days"), or None."""
    detail = insight["detail"]
    m = re.search(r"([+-−]\d[\d,]*%)", detail)
    if m:
        return m.group(1).replace("-", "−")
    m = re.search(r"(\d+h \d+m|\d+ hours?|\d+ minutes?) (earlier|later)", detail)
    if m:
        amount = m.group(1).replace(" minutes", " min").replace(" minute", " min")
        return ("−" if m.group(2) == "earlier" else "+") + amount
    m = re.search(r"after (\d[\d,]*) days", detail)
    if m:
        return f"{m.group(1)} days"
    if detail.startswith("First detected"):
        return "New"
    m = re.search(r"\((\d+%)\)", detail)
    if m:
        return m.group(1)
    return None


# Headline card styles: (background, border, ink, label, icon path), Field Journal palette.
_ICON = {
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6Z"></path>',
    "cloud": '<path d="M7 15a4 4 0 1 1 1.2-7.8A5 5 0 0 1 17.6 9 3.5 3.5 0 0 1 17 15Z"></path><path d="M9 18l-1 2M13 18l-1 2"></path>',
    "bird": '<path d="M16 7a4 4 0 0 0-7.5 1.9L4 13l4.5 1L10 20l3.6-5.2A6 6 0 0 0 20 9h-3"></path>',
    "spark": '<path d="M3 12h4l3-7 4 14 3-7h4"></path>',
}
NEWS_CARD_STYLES = {
    "conservation": ("#FBEAE3", "#F2D3C6", "#9A3A1B", "shield"),
    "weather": ("#E3F0F1", "#C9E1E4", "#1F5A66", "cloud"),
    "movement": ("#F7EEDA", "#EBDDBB", "#6B5212", "bird"),
    "other": ("#FFFDF8", "#E6DECF", "#1F5A66", "spark"),
}
_MOVEMENT_CATEGORIES = {"Arrival", "Comeback", "Absence", "Comings and goings", "Seasonal timing",
                        "Garden year", "Dawn chorus", "Species"}


def news_card_style(insight):
    """(style key, label) for a headline card: conservation, weather, comings and goings, or other."""
    if "-listed" in str(insight["headline"]) or "Red-listed" in str(insight["detail"])[:40]:
        return "conservation", "Conservation"
    if insight["category"] == "Weather":
        return "weather", "Weather"
    if insight["category"] in _MOVEMENT_CATEGORIES:
        return "movement", insight["category"]
    return "other", insight["category"]


def render_news_insight(insight, all_data=None, period_data=None, start_date=None, end_date=None,
                        weather_daily=None, index=0):
    """One headline as a card: number, headline and detail, a matching mini-chart, and a clip."""
    style_key, cat_label = news_card_style(insight)
    card_bg, card_border, accent, icon = NEWS_CARD_STYLES[style_key]
    stat = insight_stat(insight)
    visual = None
    if all_data is not None and period_data is not None and len(period_data):
        try:
            visual = news_visual(insight, prepare_news_df(all_data), prepare_news_df(period_data),
                                 start_date, end_date)
        except Exception:
            import os
            if os.environ.get("DASHBOARD_DEBUG"):
                raise
            visual = None  # a chart problem should never hide the headline itself
    species = (insight.get("chart") or {}).get("species") or insight.get("species")

    with st.container(key=f"newscard_{index}"):
        st.markdown(f"<style>.st-key-newscard_{index}{{background:{card_bg} !important;"
                    f"border-color:{card_border} !important}}</style>", unsafe_allow_html=True)
        cols = st.columns([1, 1.15], gap="medium", vertical_alignment="center") if visual else [st.container()]
        with cols[0]:
            stat_html = (f'<div class="news-stat" style="color:{accent} !important">{html.escape(stat)}</div>'
                         if stat else "")
            cat_html = (f'<div class="news-cat" style="color:{accent} !important"><span class="news-chip">'
                        f'<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" '
                        f'stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                        f'{_ICON[icon]}</svg></span>{html.escape(cat_label)}</div>')
            st.markdown(
                f'{cat_html}{stat_html}<div class="news-headline">{link_species_html(insight["headline"])}</div>'
                f'<div class="news-detail">{link_species_html(insight["detail"])}</div>'
                + ('<div class="news-detail" style="color:#b4532a;margin-top:4px">⚠ This species is unreliable '
                   'at this site: no rule reached 90% correct in calibration.</div>'
                   if species and globals().get("CALIB_RESULTS", {}).get(species, {}).get("status") == "unreliable"
                   else ""),
                unsafe_allow_html=True,
            )
            if species and start_date is not None and available_clip_keys():
                clip = find_clips(species, start_date, end_date).sort_values("Confidence", ascending=False).head(1)
                if len(clip):
                    st.audio(clip_url(clip.iloc[0]["key"]), format="audio/mpeg")
        if visual:
            fig, note = visual
            with cols[1]:
                st.plotly_chart(fig, width="stretch", key=f"news_fig_{index}_{start_date}_{end_date}",
                                config={"displayModeBar": False})
                st.caption(note)


st.markdown(
    '<div class="brand-bar"><div class="brand-chip">'
    '<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#B4492A" '
    'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M16 7a4 4 0 0 0-7.5 1.9L4 13l4.5 1L10 20l3.6-5.2A6 6 0 0 0 20 9h-3"></path></svg></div>'
    '<div><div class="brand-name">Garden Bird Dashboard</div>'
    '<div class="brand-tag">Detections across time, seasons and community composition</div></div></div>',
    unsafe_allow_html=True,
)

# ---- Sidebar filters ----
st.sidebar.header("Explore")

# ---- Species links ----
# A species name anywhere in the app links to "?sp=<name>&<filters>". Following one reloads
# the page, so the sidebar filters travel in the link and are restored here, before any
# widget is created; the profile then opens on Species → One species.
_qp = st.query_params
if "sp" in _qp:
    st.session_state["page"] = "Species"
    st.session_state["pagetabs_species"] = "One species"
    st.session_state["_open_species"] = _qp["sp"]
    st.session_state["_keep_period"] = _qp.get("period", "All time")
    st.session_state["_keep_time_of_year"] = _qp.get("toy", "Any time of year")
    if "from" in _qp and "to" in _qp:
        try:
            st.session_state["_keep_custom_range"] = (datetime.date.fromisoformat(_qp["from"]),
                                                      datetime.date.fromisoformat(_qp["to"]))
        except ValueError:
            pass
    st.session_state["f_species"] = [v for v in _qp.get("fs", "").split("|") if v]
    st.session_state["f_status"] = [v for v in _qp.get("fst", "").split("|") if v]
    try:
        if "mc" in _qp:
            st.session_state["f_min_conf"] = float(_qp["mc"])
    except ValueError:
        pass
    if _qp.get("fd") in ("verified", "one_offs", "all"):
        st.session_state["f_detections"] = _qp["fd"]
    st.query_params.clear()


def species_href(com):
    """Link to a species' profile that keeps the current sidebar filters."""
    from urllib.parse import quote, urlencode
    ss = st.session_state
    q = {}
    if ss.get("_keep_period", "All time") != "All time":
        q["period"] = ss["_keep_period"]
        if ss["_keep_period"] == "Custom dates…" and ss.get("_keep_custom_range"):
            q["from"], q["to"] = (d.isoformat() for d in ss["_keep_custom_range"])
    if ss.get("_keep_time_of_year", "Any time of year") != "Any time of year":
        q["toy"] = ss["_keep_time_of_year"]
    # A species filter that leaves the linked bird out would hide its profile, so drop it then.
    if ss.get("f_species") and com in ss["f_species"]:
        q["fs"] = "|".join(ss["f_species"])
    if ss.get("f_status"):
        q["fst"] = "|".join(ss["f_status"])
    if ss.get("f_min_conf") is not None and ss.get("f_min_conf") > globals().get("conf_floor", 0):
        q["mc"] = f'{ss["f_min_conf"]:.3f}'
    if ss.get("f_detections", "verified") != "verified":
        q["fd"] = ss["f_detections"]
    # The name goes first and unencoded (apart from characters a URL can't hold) so tables
    # can show it as the link's text.
    return "?sp=" + quote(com, safe=" '-") + ("&" + urlencode(q) if q else "")


SPECIES_LINK_COLUMNS = ("Species", "Com_Name", "BirdNET said")
SPECIES_LINK_STYLE = "color: #2E7D8C; font-weight: 600"
_table_counter = iter(range(10_000))  # unique keys for tables, in the order they're drawn


def _open_species_from_table(key, col_name, names):
    """Clicking a species cell opens its profile (same page, so every filter stays as it is)."""
    cells = st.session_state[key].selection.cells
    for cell in cells:
        row, col = (cell.get("row"), cell.get("column")) if isinstance(cell, dict) else cell
        if col == col_name and 0 <= row < len(names) and pd.notna(names[row]):
            st.session_state["page"] = "Species"
            st.session_state["pagetabs_species"] = "One species"
            st.session_state["_open_species"] = str(names[row])
            return


@functools.lru_cache(maxsize=4)
def _species_name_pattern(names):
    # Longest names first, so "Eurasian Blue Tit" wins over "Blue Tit".
    alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])({alts})(?![\w-])")


def link_species_html(text, new_tab=False):
    """Escape text for HTML, turning every species name in it into a link to its profile.

    new_tab: open the profile in a new browser tab, for pages like Calibrate where reloading
    this tab would lose your place.
    """
    text = str(text)
    names = tuple(sorted(set(species_catalog["Com_Name"].dropna().astype(str))))
    out, last = [], 0
    for m in _species_name_pattern(names).finditer(text):
        out.append(html.escape(text[last:m.start()]))
        target = 'target="_blank" rel="noopener"' if new_tab else 'target="_self"'
        out.append(f'<a class="sp-link" href="{html.escape(species_href(m[0]))}" {target}>'
                   f'{html.escape(m[0])}</a>')
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def show_table(data, column_config=None, **kwargs):
    """st.dataframe, with species names (if any) clickable: a click opens that bird's profile."""
    frame = data.data if hasattr(data, "data") and not isinstance(data, pd.DataFrame) else data
    if not isinstance(frame, pd.DataFrame) or "on_select" in kwargs:
        return st.dataframe(data, column_config=column_config, **kwargs)
    known = set(species_catalog["Com_Name"].astype(str))
    for col in SPECIES_LINK_COLUMNS:
        if col not in frame.columns:
            continue
        values = frame[col].dropna().astype(str)
        if values.empty or not values.isin(known).all():
            continue
        key = kwargs.pop("key", None) or f"species_table_{next(_table_counter)}"
        styler = data if data is not frame else frame.style
        styler = styler.map(lambda v: SPECIES_LINK_STYLE, subset=[col])
        names = frame[col].tolist()
        return st.dataframe(
            styler, column_config=column_config, key=key, selection_mode="single-cell",
            on_select=lambda: _open_species_from_table(key, col, names), **kwargs)
    return st.dataframe(data, column_config=column_config, **kwargs)


_pages = [
    "Garden News",
    "Trends",
    "Daily Rhythms",
    "Species",
    "Community",
    "Nearby Sightings",
    "Data Quality",
]
if datetime.date.today().month == 2 and datetime.date.today().day == 23:
    _pages.append("\U0001f382")

page = st.sidebar.radio(
    "View",
    _pages,
    key="page",
    label_visibility="collapsed",
)
scroll_to_top_on_change("page", page)
st.sidebar.divider()

def remembered(name, default):
    return st.session_state.get(f"_keep_{name}", default)


def remember(name, value):
    st.session_state[f"_keep_{name}"] = value
    return value


def sci_names_for_statuses(selected_statuses=(), excluded_statuses=()):
    if not selected_statuses and not excluded_statuses:
        return None
    status_mask = pd.Series(True, index=species_catalog.index)
    if selected_statuses:
        status_mask &= species_catalog["UK_Status"].isin(selected_statuses)
    if excluded_statuses:
        status_mask &= ~species_catalog["UK_Status"].isin(excluded_statuses)
    return tuple(sorted(species_catalog.loc[status_mask, "Sci_Name"].dropna().unique()))


MONTHS_FULL = [
    (1, "January"), (2, "February"), (3, "March"), (4, "April"),
    (5, "May"), (6, "June"), (7, "July"), (8, "August"),
    (9, "September"), (10, "October"), (11, "November"), (12, "December"),
]
month_num_by_name = {n: m for m, n in MONTHS_FULL}
month_names_list  = [name for _, name in MONTHS_FULL]
SEASON_MONTHS = {
    "Spring": (3, 4, 5),
    "Summer": (6, 7, 8),
    "Autumn": (9, 10, 11),
    "Winter": (12, 1, 2),
}
SEASON_LABELS = {
    "Spring": "Spring (Mar–May)",
    "Summer": "Summer (Jun–Aug)",
    "Autumn": "Autumn (Sep–Nov)",
    "Winter": "Winter (Dec–Feb)",
}

# ── When ──
# Garden News has its own date controls, so these are hidden there. Their
# last values are remembered so they come back unchanged on other pages.
show_period_filters = page != "Garden News"
conf_floor, conf_ceiling = (float(v) for v in detection_bounds(*db_signature)[2:4])
data_first = pd.to_datetime(detection_bounds(*db_signature)[0]).date()
data_last = pd.to_datetime(detection_bounds(*db_signature)[1]).date()
data_years = list(range(data_last.year, data_first.year - 1, -1))

period_options = ["All time", "Last 30 days", "Last 12 months"] + [str(y) for y in data_years] + ["Custom dates…"]
time_of_year_options = ["Any time of year"] + list(SEASON_MONTHS) + month_names_list

if show_period_filters:
    st.sidebar.subheader(":material/calendar_month: When")
    kept_period = remembered("period", "All time")
    period = remember("period", st.sidebar.selectbox(
        "Period", period_options,
        index=period_options.index(kept_period) if kept_period in period_options else 0,
        key="period",
        help="'Last 30 days' and 'Last 12 months' count back from the latest recording.",
    ))
    if period == "Custom dates…":
        kept_range = remembered("custom_range", (data_first, data_last))
        kept_range = tuple(min(max(d, data_first), data_last) for d in kept_range)
        custom_range = st.sidebar.date_input(
            "From – to", kept_range, min_value=data_first, max_value=data_last,
            key="custom_range", format="DD/MM/YYYY",
        )
        # While picking, the date input briefly holds only the start date.
        if isinstance(custom_range, (tuple, list)) and len(custom_range) == 2:
            remember("custom_range", tuple(custom_range))
    kept_toy = remembered("time_of_year", "Any time of year")
    time_of_year = remember("time_of_year", st.sidebar.selectbox(
        "Time of year", time_of_year_options,
        index=time_of_year_options.index(kept_toy) if kept_toy in time_of_year_options else 0,
        format_func=lambda v: SEASON_LABELS.get(v, v),
        key="time_of_year",
        help="Limit to one season or month, across every year in the period.",
    ))
else:
    st.sidebar.subheader(":material/calendar_month: When")
    st.sidebar.caption("Garden News has its own date controls at the top of the page.")
    period = remembered("period", "All time")
    time_of_year = remembered("time_of_year", "Any time of year")

if period == "Last 30 days":
    start_date, end_date = data_last - datetime.timedelta(days=29), data_last
elif period == "Last 12 months":
    start_date, end_date = data_last - datetime.timedelta(days=364), data_last
elif period.isdigit():
    start_date = max(datetime.date(int(period), 1, 1), data_first)
    end_date = min(datetime.date(int(period), 12, 31), data_last)
elif period == "Custom dates…":
    start_date, end_date = remembered("custom_range", (data_first, data_last))
else:
    start_date, end_date = data_first, data_last

if time_of_year in SEASON_MONTHS:
    selected_months = SEASON_MONTHS[time_of_year]
elif time_of_year in month_num_by_name:
    selected_months = (month_num_by_name[time_of_year],)
else:
    selected_months = ()
selected_years = []

# ── Which birds ──
active_bird_filters = sum([
    bool(st.session_state.get("f_species")),
    bool(st.session_state.get("f_status")),
    st.session_state.get("f_min_conf", conf_floor) > conf_floor,
    st.session_state.get("f_detections", "verified") != "verified",
])
with st.sidebar.expander(
    ":material/tune: Filter birds" + (f" ({active_bird_filters} active)" if active_bird_filters else ""),
    expanded=False,
):
    available_species_rows, _ = detection_dimensions(*db_signature)
    available_species = sorted({row[1] for row in available_species_rows if row[1] is not None})
    if st.session_state.get("f_species"):
        st.session_state["f_species"] = [v for v in st.session_state["f_species"] if v in available_species]
    species_list = st.multiselect("Species", available_species, key="f_species",
                                  placeholder="All species")
    status_species_rows, _ = detection_dimensions(*db_signature, species=tuple(species_list))
    status_sci_names = {row[0] for row in status_species_rows}
    available_statuses = sorted(
        species_catalog.loc[species_catalog["Sci_Name"].isin(status_sci_names), "UK_Status"].dropna().unique()
    )
    if st.session_state.get("f_status"):
        st.session_state["f_status"] = [v for v in st.session_state["f_status"] if v in available_statuses]
    status_list = st.multiselect("UK status", available_statuses, key="f_status",
                                 placeholder="All statuses")
    if "f_min_conf" in st.session_state:
        st.session_state["f_min_conf"] = min(max(float(st.session_state["f_min_conf"]), conf_floor), conf_ceiling)
    min_conf = st.slider(
        "Minimum confidence", conf_floor, conf_ceiling,
        # A value restored from a link is already in session state; passing a default too warns.
        **({} if "f_min_conf" in st.session_state else {"value": conf_floor}), key="f_min_conf",
        help=(
            "How sure BirdNET was of each identification. It starts at the lowest "
            "confidence the recorder saves, so nothing is hidden by default. Raising it "
            "hides less certain detections but also a lot of genuine ones. To check a doubtful "
            "species, calibrate it on Data Quality → Calibrate."
        ),
    )
    DETECTION_FILTERS = {
        "verified": "Verified (recommended)",
        "one_offs": "Hide one-off detections",
        "all": "Everything BirdNET recorded",
    }
    detection_filter = st.selectbox(
        "Detections to show", list(DETECTION_FILTERS), format_func=DETECTION_FILTERS.get,
        key="f_detections",
        help=(
            "Verified: species calibrated on Data Quality → Calibrate use their own measured rule "
            "(chosen to be at least 90% correct); other species hide one-off detections. "
            "Hide one-off detections: leaves out a species on any day it was detected only once. "
            "Everything: no filtering."
        ),
    )
    hide_one_offs = detection_filter != "all"

selected_status_sci_names = sci_names_for_statuses(tuple(status_list))
# Species are never hidden because of their status; only the one-off rule and the
# user's own species/status choices filter the data.
filtered_status_sci_names = sci_names_for_statuses(tuple(status_list))

# Calibration rules from the blind answers (empty until species reach the minimum).
CALIB_RESULTS = current_calibration()
CALIB_RULES_JSON = json.dumps(
    {com: r["rule"] for com, r in CALIB_RESULTS.items() if r["status"] == "calibrated"}, sort_keys=True)

query_common = {
    "min_conf": min_conf,
    "species": tuple(species_list),
    "sci_names": filtered_status_sci_names,
    "detection_filter": detection_filter,
    "calib_rules_json": CALIB_RULES_JSON,
}
query_dated = {
    **query_common,
    "start_date": start_date,
    "end_date": end_date,
    "years": tuple(selected_years),
}

review_df = pd.DataFrame()
_filtered_pre_season_month = pd.DataFrame()
if page == "Garden News":
    daily_base = load_detection_rows(
        *db_signature,
        catalog_signature,
        **query_common,
    )
    if daily_base["timestamp"].isna().any():
        daily_base = daily_base.dropna(subset=["timestamp"])
    filtered = daily_base
elif page == "Daily Rhythms" and st.session_state.get("tod_compare", "Nothing") != "Nothing":
    # Month/season comparisons choose their own months, so load without the
    # sidebar's season/month filter and apply it in pandas for the other charts
    # (one query instead of two; the row cache only holds one result).
    _filtered_pre_season_month = load_detection_rows(
        *db_signature,
        catalog_signature,
        **query_dated,
    )
    filtered = (
        _filtered_pre_season_month[_filtered_pre_season_month["month"].isin(selected_months)]
        if selected_months
        else _filtered_pre_season_month
    )
    daily_base = pd.DataFrame()
else:
    filtered = load_detection_rows(
        *db_signature,
        catalog_signature,
        **query_dated,
        months=tuple(selected_months),
    )
    daily_base = pd.DataFrame()

if page == "Data Quality":
    # Taken from the table already loaded, not a second query: the loader's cache holds
    # few tables, so a second load evicted the first and every rerun (e.g. each
    # calibration answer) rebuilt the whole table, growing memory until the app was killed.
    review_df = filtered[filtered["UK_Status"] == "Review Recording"]

daily_available_dates = (
    sorted(daily_base["timestamp"].dt.date.unique().tolist())
    if page == "Garden News"
    else []
)

# ---- Which species respond to the weather ----
WEATHER_MORE = "#2f6f9f"   # blue: more active (validated as a pair for colour-blind readers)
WEATHER_LESS = "#b4552f"   # orange: less active
WEATHER_EFFECT_VARS = {
    # label: (column, high group, low group)
    "Wind": ("wind_max", "the windiest third of days", "the calmest third"),
    "Rain": ("precip_sum", "rainy days", "dry days"),
    "Warmth": ("temp_max", "the warmest third of days", "the coolest third"),
}


@st.cache_data(max_entries=12, show_spinner="Comparing species across the weather…")
def species_weather_effects(day_counts, weather, variable, rain_thresh, n_boot=1000):
    """How much more (or less) active each species is in one kind of weather.

    Like is compared with like: each day is compared only with days in the same
    month, so warm days aren't just summer days. A species' activity on a day is its
    detections divided by its average for that month (months it was heard on 3+ days).
    The effect is mean activity on "high" days (windiest/warmest third of that month's
    days, or rainy days) divided by mean activity on "low" days, minus 1.

    95% ranges come from resampling days (bootstrap, 1,000 draws). Because many species
    are tested at once, the "clear" label also needs a false discovery rate of 10% or
    less (Benjamini & Hochberg 1995).
    """
    counts = day_counts.pivot_table(index="date", columns="Com_Name", values="n",
                                    aggfunc="sum", fill_value=0)
    wx = weather.set_index("date")[variable].dropna()
    days = sorted(set(counts.index) & set(wx.index))  # days the recorder was running
    if len(days) < 30:
        return pd.DataFrame()
    counts = counts.reindex(days, fill_value=0)
    x = wx.reindex(days).to_numpy(dtype=float)
    mcode, _ = pd.factorize(pd.Index([pd.Timestamp(d).to_period("M") for d in days]))
    if variable == "precip_sum":
        high, low = x >= rain_thresh, x < rain_thresh
    else:
        q1 = pd.Series(x).groupby(mcode).transform(lambda v: v.quantile(1 / 3)).to_numpy()
        q2 = pd.Series(x).groupby(mcode).transform(lambda v: v.quantile(2 / 3)).to_numpy()
        high, low = x >= q2, x <= q1

    return compare_day_groups(counts, high, low, month_codes=mcode, n_boot=n_boot)


def compare_day_groups(counts, high, low, month_codes=None, min_heard_days=20, min_group=8, n_boot=1000,
                       relative_to_all=False):
    """Each species' mean daily activity on `high` days divided by `low` days, with uncertainty.

    `counts` is a days × species table. With `month_codes`, each day is first divided by
    the species' average for its month (months heard on 3+ days), so only like-for-like
    days are compared. With `relative_to_all`, each species' ratio is divided by the
    ratio for all birds together, so a species that merely follows a general rise or
    fall isn't flagged. 95% ranges come from resampling days (bootstrap); the "clear"
    label also needs a 10% false discovery rate across species (Benjamini & Hochberg 1995).
    """
    rng = np.random.default_rng(0)
    rows = []
    total = counts.sum(axis=1).to_numpy(dtype=float)
    if relative_to_all:
        # Same resampled days for every species and for the total, so the ratios pair up.
        hi_days, lo_days = np.flatnonzero(high), np.flatnonzero(low)
        draw_h = hi_days[rng.integers(0, len(hi_days), (n_boot, len(hi_days)))] if len(hi_days) else None
        draw_l = lo_days[rng.integers(0, len(lo_days), (n_boot, len(lo_days)))] if len(lo_days) else None
        t_ratio = total[high].mean() / max(total[low].mean(), 1e-9)
        t_log = (np.log(np.maximum(total[draw_h].mean(axis=1), 1e-9))
                 - np.log(np.maximum(total[draw_l].mean(axis=1), 1e-9))) if draw_h is not None else 0
    series = {"All birds": total}
    series.update({sp: counts[sp].to_numpy(dtype=float) for sp in counts.columns})
    for sp, y in series.items():
        if month_codes is not None:
            mcode = month_codes
            n_months = mcode.max() + 1
            heard_days = np.bincount(mcode, weights=(y > 0).astype(float), minlength=n_months)
            active = heard_days[mcode] >= 3
            month_mean = (np.bincount(mcode[active], weights=y[active], minlength=n_months)
                          / np.maximum(np.bincount(mcode[active], minlength=n_months), 1))
            rel = np.where(active, y / np.where(month_mean[mcode] > 0, month_mean[mcode], 1), np.nan)
        else:
            active = np.ones(len(y), dtype=bool)
            rel = y
        if (y[active] > 0).sum() < min_heard_days:
            continue
        h, l = rel[active & high], rel[active & low]
        if len(h) < min_group or len(l) < min_group or h.mean() == 0 or l.mean() == 0:
            continue
        ratio = h.mean() / l.mean()
        if relative_to_all and sp != "All birds":
            log_ratio = (np.log(np.maximum(y[draw_h].mean(axis=1), 1e-9))
                         - np.log(np.maximum(y[draw_l].mean(axis=1), 1e-9))) - t_log
            ratio = ratio / t_ratio
        else:
            bh = rng.choice(h, (n_boot, len(h))).mean(axis=1)
            bl = rng.choice(l, (n_boot, len(l))).mean(axis=1)
            log_ratio = np.log(np.maximum(bh, 1e-9)) - np.log(np.maximum(bl, 1e-9))
        lo, hi = np.exp(np.percentile(log_ratio, [2.5, 97.5]))
        p = min(1.0, 2 * min((log_ratio <= 0).mean(), (log_ratio >= 0).mean()) + 1 / n_boot)
        rows.append({"Species": sp, "ratio": ratio, "lo": lo, "hi": hi, "p": p,
                     "n_high": len(h), "n_low": len(l)})
    res = pd.DataFrame(rows)
    if res.empty:
        return res
    sp_mask = res["Species"] != "All birds"
    ps = res.loc[sp_mask, "p"].to_numpy()
    if len(ps):
        order = np.argsort(ps)
        adj = ps[order] * len(ps) / np.arange(1, len(ps) + 1)
        q = np.empty(len(ps))
        q[order] = np.minimum(np.minimum.accumulate(adj[::-1])[::-1], 1)
        res.loc[sp_mask, "q"] = q
    excludes_zero = (res["lo"] > 1) | (res["hi"] < 1)
    res["evidence"] = np.where(excludes_zero & (res["q"] <= 0.10), "Clear",
                               np.where(excludes_zero, "Possible", "No clear difference"))
    return res.sort_values("ratio").reset_index(drop=True)


@st.cache_data(max_entries=8, show_spinner=False)
def unusual_this_week(day_counts, running_days, end_date, n_boot=1000):
    """Species much busier or quieter in the 7 days to end_date than in the 28 days before.

    Only days the recorder was running count. Needs a species to be heard on 5+ of the
    35 days, with 5+ running days in the week and 14+ in the four weeks before.
    """
    end = pd.Timestamp(end_date)
    window = pd.date_range(end - pd.Timedelta(days=34), end)
    days = [d for d in window if d.date() in running_days]
    if len(days) < 19:
        return pd.DataFrame()
    counts = day_counts.assign(date=pd.to_datetime(day_counts["date"])).pivot_table(
        index="date", columns="Com_Name", values="n", aggfunc="sum", fill_value=0).reindex(days, fill_value=0)
    idx = pd.DatetimeIndex(days)
    week = np.asarray(idx > end - pd.Timedelta(days=7))
    return compare_day_groups(counts, week, ~week, min_heard_days=5, min_group=5, n_boot=n_boot,
                              relative_to_all=True)


def effect_dot_plot(shown, all_birds, axis_title, key, more="More active", less="Less active"):
    """Dot-and-range chart of activity ratios: blue = more, orange = less; filled = clear."""
    fig = go.Figure()
    for (direction, colour), part in shown.groupby(
            [np.where(shown["ratio"] > 1, more, less),
             np.where(shown["ratio"] > 1, WEATHER_MORE, WEATHER_LESS)]):
        for evidence, sub in part.groupby("evidence"):
            clear = evidence == "Clear"
            fig.add_trace(go.Scatter(
                x=sub["ratio"], y=sub["Species"], mode="markers",
                name=f"{direction} · {evidence.lower()}",
                marker=dict(size=10, color=colour if clear else "#ffffff", line=dict(width=2, color=colour)),
                error_x=dict(type="data", symmetric=False, array=sub["hi"] - sub["ratio"],
                             arrayminus=sub["ratio"] - sub["lo"], color=colour, thickness=2, width=0),
                customdata=np.stack([
                    sub["ratio"].map(ratio_label), sub["lo"].map(ratio_label),
                    sub["hi"].map(ratio_label), sub["n_high"], sub["n_low"]], axis=-1),
                hovertemplate=("<b>%{y}</b><br>%{customdata[0]} activity "
                               "(95% range %{customdata[1]} to %{customdata[2]})<br>"
                               "%{customdata[3]} vs %{customdata[4]} days<extra></extra>"),
            ))
    fig.add_vline(x=1, line=dict(color="#6b6a63", width=1))
    if len(all_birds):
        ab = float(all_birds["ratio"].iloc[0])
        fig.add_trace(go.Scatter(
            x=[ab, ab], y=[shown["Species"].iloc[0], shown["Species"].iloc[-1]], mode="lines",
            line=dict(color="#6b6a63", width=1.5, dash="dash"),
            name=f"All birds ({ratio_label(ab)})", hoverinfo="skip"))
    # Axis from −80% to +400%, widened only as far as needed to show every dot;
    # long ranges run off the edge (hover shows them in full).
    ticks = [0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 5, 10]
    x_lo = min(0.2, shown["ratio"].min() / 1.3)
    x_hi = max(5, shown["ratio"].max() * 1.3)
    fig.update_layout(
        height=max(260, 34 * len(shown) + 110),
        xaxis=dict(type="log", title=axis_title,
                   tickvals=ticks, ticktext=["−90%", "−75%", "−50%", "−25%", "no change",
                                             "+50%", "+100%", "+200%", "+400%", "+900%"],
                   range=[np.log10(x_lo), np.log10(x_hi)]),
        yaxis=dict(title="", categoryorder="array", categoryarray=list(shown["Species"])),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None),
        margin=dict(t=70),
    )
    st.plotly_chart(style_fig(fig), width="stretch", key=key)


def effect_table(spp):
    table = spp.sort_values("ratio", ascending=False).assign(
        Change=lambda t: t["ratio"].map(ratio_label),
        Range=lambda t: t["lo"].map(ratio_label) + " to " + t["hi"].map(ratio_label),
        Days=lambda t: t["n_high"].astype(str) + " vs " + t["n_low"].astype(str),
    )[["Species", "Change", "Range", "evidence", "Days"]].rename(
        columns={"Range": "95% range", "evidence": "Evidence"})
    show_table(table, hide_index=True, width="stretch")


def chao2_estimate(days_per_species, n_days):
    """Bias-corrected Chao2 estimate of how many species are detectable, with a 95% range.

    Uses how many species were heard on exactly one day (Q1) and exactly two days (Q2)
    out of n_days of recording (Chao 1987; variance and log-normal interval as in
    Colwell's EstimateS). Returns (observed, estimate, low, high).
    """
    inc = np.asarray(days_per_species)
    observed = int(len(inc))
    if n_days < 2 or observed == 0:
        return observed, float(observed), float(observed), float(observed)
    q1, q2 = int((inc == 1).sum()), int((inc == 2).sum())
    a = (n_days - 1) / n_days
    extra = a * q1 * (q1 - 1) / (2 * (q2 + 1))
    var = (extra + a ** 2 * q1 * (2 * q1 - 1) ** 2 / (4 * (q2 + 1) ** 2)
           + a ** 2 * q1 ** 2 * q2 * (q1 - 1) ** 2 / (4 * (q2 + 1) ** 4))
    if extra <= 0:
        return observed, float(observed), float(observed), float(observed)
    k = np.exp(1.96 * np.sqrt(np.log(1 + var / extra ** 2)))
    return observed, observed + extra, observed + extra / k, observed + extra * k


def ratio_label(ratio):
    """A ratio as a signed percentage change, e.g. 1.25 → '+25%'."""
    return f"{(ratio - 1) * 100:+.0f}%"


def default_daily_overview_date(available_dates):
    if not available_dates:
        return None
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    eligible_dates = [d for d in available_dates if d <= yesterday]
    return eligible_dates[-1] if eligible_dates else available_dates[-1]

daily_selected_date = None
if daily_available_dates:
    _daily_default = default_daily_overview_date(daily_available_dates)
    if st.session_state.get("daily_overview_date") not in daily_available_dates:
        st.session_state["daily_overview_date"] = _daily_default
    daily_selected_date = st.session_state["daily_overview_date"]

daily_period_mode = st.session_state.get("daily_period_mode", DAILY_PERIOD_OPTIONS[0])
if daily_period_mode not in DAILY_PERIOD_OPTIONS:
    daily_period_mode = DAILY_PERIOD_OPTIONS[0]
daily_window_start, daily_window_end = daily_period_bounds(daily_selected_date, daily_period_mode)
daily_period_filtered = filter_date_window(daily_base, daily_window_start, daily_window_end)

# ---- Page summary numbers ----
# Each page shows its own headline numbers (or none) rather than one shared row.
def summary_row(items):
    """Render a row of headline metrics: [(label, value, help-or-None), ...]."""
    cols = st.columns(len(items))
    for col, (label, value, help_text) in zip(cols, items):
        col.metric(label, value, help=help_text)


def hour_range_label(hour):
    """A one-hour slot in short 12-hour form: 10 → '10–11am', 12 → '12–1pm', 23 → '11pm–12am'."""
    def h12(h):
        h %= 24
        return (h % 12 or 12), ("am" if h < 12 else "pm")
    (a, am), (b, bm) = h12(hour), h12(hour + 1)
    return f"{a}–{b}{bm}" if am == bm else f"{a}{am}–{b}{bm}"


def clock(minutes):
    """Format minutes after midnight as HH:MM."""
    minutes = int(round(minutes))
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def sun_times_for(df):
    """Local sunrise/sunset per date covering df's detections, or None."""
    d = df.dropna(subset=["timestamp"])
    if d.empty or d["Lat"].isna().all() or d["Lon"].isna().all():
        return None
    _, daily = fetch_weather(
        float(d["Lat"].mode().iloc[0]), float(d["Lon"].mode().iloc[0]),
        d["timestamp"].min().strftime("%Y-%m-%d"), d["timestamp"].max().strftime("%Y-%m-%d"),
    )
    if daily is None or "sunrise_local" not in daily.columns:
        return None
    return daily[["date", "sunrise_local", "sunset_local"]]


def news_period_comparison(all_data, start_date, end_date):
    """Typical detections/species for a period of this length, for KPI deltas.

    Uses the same definition as the news feed's "vs the typical day/week"
    headlines: the median over every same-length window on record.
    Returns (detections, species, label) or None if there's too little history.
    """
    days = (end_date - start_date).days + 1
    dated = all_data.dropna(subset=["timestamp"])
    if dated.empty:
        return None
    dates = dated["timestamp"].dt.date
    all_dates = pd.date_range(dates.min(), dates.max(), freq="D").date
    daily_counts = dated.groupby(dates).size().reindex(all_dates, fill_value=0)
    window_counts = daily_counts.rolling(days, min_periods=days).sum().dropna()
    if len(window_counts) < 5:
        return None
    # Day x species presence grid; a species counts in a window if it was heard
    # on any day of it. (Avoids storing Python sets in a Series, which pandas 3
    # silently turns into empty values.)
    presence = (
        pd.crosstab(dates, dated["Com_Name"]).gt(0)
        .reindex(all_dates, fill_value=False)
        .astype(int)
    )
    window_species = presence.rolling(days, min_periods=days).max().dropna().sum(axis=1)
    label = "vs a typical day" if days == 1 else f"vs a typical {days}-day period"
    return float(window_counts.median()), float(window_species.median()), label


def pct_delta(value, baseline):
    if baseline is None or baseline == 0:
        return None
    return f"{(value - baseline) / baseline * 100:+.0f}%"


# ── Garden News ─────────────────────────────────────────────────────────────
if page == "Garden News":
    if not daily_available_dates:
        st.info("No dated detections are available for the current species, status, and confidence filters.")
    else:
        current_idx = daily_available_dates.index(daily_selected_date)
        date_col, controls_col = st.columns([1.7, 1], gap="large")
        with controls_col:
            daily_period_mode = st.radio(
                "Period",
                DAILY_PERIOD_OPTIONS,
                horizontal=True,
                key="daily_period_mode",
                label_visibility="collapsed",
            )

        daily_window_start, daily_window_end = daily_period_bounds(daily_selected_date, daily_period_mode)
        daily_period_filtered = filter_date_window(daily_base, daily_window_start, daily_window_end)
        single_day = daily_window_start == daily_window_end

        with date_col:
            st.markdown(
                f"""
<div class="daily-date-panel">
  <div class="date-kicker">Garden News</div>
  <div class="daily-date-title">{html.escape(format_period_label(daily_window_start, daily_window_end))}</div>
</div>
""",
                unsafe_allow_html=True,
            )
        with controls_col:
            st.markdown('<div class="daily-controls-spacer"></div>', unsafe_allow_html=True)
            prev_col, latest_col, next_col = st.columns([0.55, 1.2, 0.55], gap="small")
            with prev_col:
                if st.button("‹", width="stretch", disabled=current_idx == 0, help="Previous day", key="daily_prev_day"):
                    st.session_state["daily_overview_date"] = daily_available_dates[current_idx - 1]
                    st.rerun()
            with latest_col:
                if st.button("Latest", width="stretch", disabled=current_idx == len(daily_available_dates) - 1, key="daily_latest_day"):
                    st.session_state["daily_overview_date"] = daily_available_dates[-1]
                    st.rerun()
            with next_col:
                if st.button("›", width="stretch", disabled=current_idx == len(daily_available_dates) - 1, help="Next day", key="daily_next_day"):
                    st.session_state["daily_overview_date"] = daily_available_dates[current_idx + 1]
                    st.rerun()

        daily_view = daily_period_filtered.dropna(subset=["timestamp"]).copy(deep=False)
        daily_view["hour"] = daily_view["timestamp"].dt.hour

        if len(daily_view) == 0:
            st.info("No detections were recorded for this period under the current filters.")
        else:
            # ── Headline numbers ──
            comparison = news_period_comparison(daily_base, daily_window_start, daily_window_end)
            base_n, base_species, cmp_label = comparison if comparison else (None, None, "")
            n_det = len(daily_view)
            n_species = daily_view["Com_Name"].nunique()
            hourly_total = daily_view.groupby("hour").size().reindex(range(24), fill_value=0)
            busiest_hour = int(hourly_total.idxmax())

            # ── Weather ──
            weather_daily = None
            if {"Lat", "Lon"}.issubset(daily_base.columns) and daily_base["Lat"].notna().any() and daily_base["Lon"].notna().any():
                # Fetch the whole record once (cached, and shared with the headline charts)
                # and take this period from it, rather than a new request for every date viewed.
                _, season_weather = fetch_weather(
                    float(daily_base["Lat"].mode().iloc[0]), float(daily_base["Lon"].mode().iloc[0]),
                    daily_base["timestamp"].min().strftime("%Y-%m-%d"),
                    daily_base["timestamp"].max().strftime("%Y-%m-%d"),
                )
                if season_weather is not None:
                    weather_daily = season_weather[
                        (season_weather["date"] >= daily_window_start) & (season_weather["date"] <= daily_window_end)
                    ].reset_index(drop=True)

            weather_row = None
            if weather_daily is not None and len(weather_daily) and single_day:
                match = weather_daily[weather_daily["date"] == daily_window_end]
                weather_row = match.iloc[0] if len(match) else None
            # Four equal summary cards, each with a line icon (tints come from the theme).
            k_cols = st.columns(4 if weather_daily is not None and len(weather_daily) else 3)
            k_cols[0].metric("Detections", f"{n_det:,}", pct_delta(n_det, base_n), icon=":material/graphic_eq:",
                             help=f"Change {cmp_label}" if cmp_label else None)
            k_cols[1].metric("Species", f"{n_species:,}",
                             None if base_species is None else f"{n_species - base_species:+.0f}",
                             icon=":material/flutter_dash:",
                             help=f"Change {cmp_label}" if cmp_label else None)
            k_cols[2].metric("Busiest hour", hour_range_label(busiest_hour),
                             f"{int(hourly_total.max()):,} detections", delta_color="off", delta_arrow="off",
                             icon=":material/schedule:")
            if len(k_cols) == 4:
                if weather_row is not None:
                    w_value = f"{weather_row['temp_max']:.0f}° / {weather_row['temp_min']:.0f}°"
                    w_note = f"{weather_row['precip_sum']:.1f} mm · {weather_row['wind_max']:.0f} km/h"
                    wet = weather_row["precip_sum"] >= 1
                else:
                    w_value = f"{weather_daily['temp_max'].mean():.0f}° / {weather_daily['temp_min'].mean():.0f}°"
                    w_note = (f"{weather_daily['precip_sum'].sum():.1f} mm · "
                              f"≤{weather_daily['wind_max'].max():.0f} km/h")
                    wet = weather_daily["precip_sum"].sum() >= 1
                k_cols[3].metric("Weather" if weather_row is not None else "Weather (average)", w_value, w_note,
                                 delta_color="off", delta_arrow="off",
                                 icon=":material/rainy:" if wet else ":material/partly_cloudy_day:",
                                 help="Day's high / low temperature, total rain and strongest wind (Open-Meteo).")

            # ── Activity through the day ──
            st.subheader("Activity through the day")
            if weather_row is not None:
                st.caption(f"Daylight {weather_row['sunrise_local']:%H:%M}–{weather_row['sunset_local']:%H:%M}.")
            hour_df = hourly_total.rename_axis("Hour").reset_index(name="Detections")
            if not single_day:
                hour_df["Detections"] = hour_df["Detections"] / (
                    (daily_window_end - daily_window_start).days + 1
                )
            activity_colour = colour_by_control("activity_colour_by")
            y_label = "Detections per day" if not single_day else "Detections"
            if activity_colour == "None":
                fig = px.bar(hour_df, x="Hour", y="Detections", labels={"Detections": y_label, "Hour": "Hour of day"})
                fig.update_traces(marker_color=PRIMARY, marker_line_width=0,
                                  hovertemplate="%{x}:00 — %{y:.0f} detections<extra></extra>")
            else:
                # Each hour's bar split into the chosen categories (a small hour × category count).
                a_attrs = species_attributes(daily_view["Com_Name"].astype(str).unique())[activity_colour]
                by_cat = (daily_view.assign(cat=daily_view["Com_Name"].astype(str).map(a_attrs))
                          .groupby(["hour", "cat"]).size().rename("Detections").reset_index())
                if not single_day:
                    by_cat["Detections"] = by_cat["Detections"] / ((daily_window_end - daily_window_start).days + 1)
                a_cmap, a_order = attribute_colours(activity_colour, by_cat["cat"])
                fig = px.bar(by_cat, x="hour", y="Detections", color="cat", color_discrete_map=a_cmap,
                             category_orders={"cat": a_order},
                             labels={"Detections": y_label, "hour": "Hour of day", "cat": activity_colour})
                fig.update_traces(marker_line_width=0,
                                  hovertemplate="%{x}:00 · %{fullData.name}: %{y:.0f} detections<extra></extra>")
                # Legend under the axis title: the top edge carries the sunrise/sunset labels.
                fig.update_layout(barmode="stack",
                                  legend=dict(title=activity_colour, orientation="h", yanchor="top", y=-0.3,
                                              xanchor="left", x=0), margin=dict(b=90))
            if weather_row is not None:
                for label, moment in (("Sunrise", weather_row["sunrise_local"]), ("Sunset", weather_row["sunset_local"])):
                    x = moment.hour + moment.minute / 60 - 0.5
                    fig.add_vline(x=x, line_dash="dot", line_color="#b8862f", line_width=1.5)
                    fig.add_annotation(x=x, y=1, yref="paper", text=f"{label} {moment:%H:%M}",
                                       showarrow=False, yanchor="bottom", font=dict(size=11, color="#8a6420"))
            fig.update_layout(xaxis=dict(dtick=1, range=[-0.5, 23.5]),
                              height=300 if activity_colour == "None" else 400, bargap=0.15)
            st.plotly_chart(style_fig(fig), width="stretch")
            if activity_colour == "Conservation":
                conservation_key()

            # ── Who was about ──
            st.subheader("Who was about")
            st.caption("Each row is a species, busiest first. Darker cells mean more detections in that hour.")
            species_counts = daily_view["Com_Name"].value_counts()
            species_order = species_counts.index.tolist()
            about_colour = colour_by_control("about_colour_by")
            w_attrs = species_attributes(species_order)
            if about_colour != "None":
                # Group the rows by the chosen category (busiest first within each group).
                w_cmap, w_order = attribute_colours(about_colour, w_attrs[about_colour])
                rank = {c: i for i, c in enumerate(w_order)}
                species_order = sorted(species_order, key=lambda sp: (
                    rank.get(w_attrs.at[str(sp), about_colour], 99), -species_counts[sp]))
                w_attrs = w_attrs.loc[[str(sp) for sp in species_order]]
            heatmap_counts = (
                daily_view.groupby(["Com_Name", "hour"])
                .size()
                .unstack(fill_value=0)
                .reindex(index=species_order, columns=range(24), fill_value=0)
            )
            w_about = species_hover_lines(w_attrs)
            row_labels = [f"{sp} ({species_counts[sp]:,})" for sp in species_order]
            heat = go.Heatmap(
                z=heatmap_counts.values, x=list(range(24)), y=row_labels, colorscale=HEATMAP_SCALE,
                showscale=False, xgap=1, ygap=1, customdata=np.array([[a] * 24 for a in w_about]),
                hovertemplate="%{y}<br>%{x}:00: %{z} detections<br>%{customdata}<extra></extra>")
            if about_colour == "None":
                fig = go.Figure(heat)
                fig.update_layout(xaxis=dict(dtick=1, side="top", title="Hour of day"),
                                  yaxis=dict(autorange="reversed"))
            else:
                # A solid colour strip beside the names (with a real legend), so the category reads
                # at a glance without competing with the heatmap's own greens.
                fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.025, 0.975],
                                    horizontal_spacing=0.006)
                cats = w_attrs[about_colour].tolist()
                for cat in w_order:
                    rows = [lbl for lbl, c in zip(row_labels, cats) if c == cat]
                    fig.add_trace(go.Scatter(
                        x=[0] * len(rows), y=rows, mode="markers", name=cat,
                        marker=dict(symbol="square", size=18, color=w_cmap.get(cat, "#8c9c8c")),
                        hovertemplate=f"%{{y}}<br>{html.escape(about_colour)}: {html.escape(cat)}<extra></extra>",
                    ), row=1, col=1)
                fig.add_trace(heat, row=1, col=2)
                fig.update_xaxes(visible=False, range=[-0.5, 0.5], row=1, col=1)
                fig.update_xaxes(dtick=1, side="top", title="Hour of day", row=1, col=2)
                fig.update_yaxes(autorange="reversed", row=1, col=1)
                # Legend under the grid (the hour axis is on top), with room reserved for it.
                fig.update_layout(legend=dict(title=about_colour, orientation="h", yanchor="top", y=-0.03,
                                              xanchor="left", x=0), margin=dict(b=64))
            fig.update_layout(height=max(320, len(row_labels) * 24 + (120 if about_colour != "None" else 80)))
            st.plotly_chart(style_fig(fig), width="stretch")

            if available_clip_keys():
                st.subheader("Listen")
                listen_sp = st.selectbox(
                    "Hear recordings of", species_order, key="news_listen_species",
                    help="The most confident recordings of this species from the period shown.",
                )
                listen = find_clips(listen_sp, daily_window_start, daily_window_end)
                if listen.empty:
                    st.caption(f"No recordings of {listen_sp} were saved for this period. "
                               "The recorder keeps a clip for only some detections.")
                else:
                    show_clips(listen.sort_values("Confidence", ascending=False).head(3))

            n_waiting, n_newest, n_newest_sp = calibration_waiting()
            if n_waiting:
                with st.container(border=True, key="calib_nudge"):
                    nudge_text, nudge_btn = st.columns([3, 1], vertical_alignment="center")
                    if n_newest:
                        msg = (f":material/hearing: **{n_newest} new calibration clip{'s' if n_newest != 1 else ''}** from last "
                               f"night's sample, across {n_newest_sp} species")
                        if n_waiting > n_newest:
                            msg += f" ({n_waiting - n_newest:,} older still waiting)"
                    else:
                        msg = f":material/hearing: **{n_waiting:,} calibration clip{'s' if n_waiting != 1 else ''}** still waiting"
                    nudge_text.markdown(msg + ". A few answers a day measure how accurate each species is.")
                    nudge_btn.button("Answer them", key="calib_nudge_go", width="stretch",
                                     on_click=open_calibration_queue,
                                     help="Opens Data Quality → Calibrate. Clips are played blind, without "
                                          "scores or what else was heard that day, so answers stay unbiased.")

            with st.expander(f"Full species list ({len(species_order)})"):
                fmt = "%H:%M" if single_day else "%d %b %H:%M"
                species_table = (
                    daily_view.groupby("Com_Name")
                    .agg(
                        Detections=("Com_Name", "size"),
                        First=("timestamp", "min"),
                        Last=("timestamp", "max"),
                        Status=("UK_Status", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                        Diet=("Diet", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                        Conservation=("Conservation", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                    )
                    .sort_values("Detections", ascending=False)
                    .rename_axis("Species")
                    .reset_index()
                )
                species_table["First"] = species_table["First"].dt.strftime(fmt)
                species_table["Last"] = species_table["Last"].dt.strftime(fmt)
                show_table(species_table, hide_index=True, width="stretch")

            # ── Comings and goings ──
            st.divider()
            st.subheader("Comings and goings")
            fortnight_start = daily_window_end - datetime.timedelta(days=13)
            st.caption(f"The fortnight to {daily_window_end:%A %d %B %Y}, compared with the 30 days before it.")
            cg = daily_base.dropna(subset=["timestamp"]).assign(date=lambda d: d["timestamp"].dt.date)
            cg = cg[cg["date"] <= daily_window_end]
            recent = cg[cg["date"] >= fortnight_start]
            before = cg[(cg["date"] < fortnight_start)
                        & (cg["date"] >= fortnight_start - datetime.timedelta(days=30))]
            ever_before = set(cg.loc[cg["date"] < fortnight_start, "Com_Name"])

            arrivals = (
                recent[~recent["Com_Name"].isin(set(before["Com_Name"]))]
                .groupby("Com_Name")
                .agg(first=("timestamp", "min"), detections=("Com_Name", "size"))
                .sort_values("first", ascending=False)
                .reset_index()
            )
            arrivals["note"] = np.where(arrivals["Com_Name"].isin(ever_before), "Returning", "First ever")

            regular_days = before.groupby("Com_Name")["date"].nunique()
            quiet = regular_days[(regular_days >= 5) & ~regular_days.index.isin(set(recent["Com_Name"]))]
            gone_quiet = (
                before[before["Com_Name"].isin(quiet.index)]
                .groupby("Com_Name")["timestamp"].max()
                .rename("last").to_frame()
                .join(quiet.rename("days"))
                .sort_values("days", ascending=False)
                .reset_index()
            )

            cg_l, cg_r = st.columns(2, gap="large")
            with cg_l:
                st.markdown(f"**New arrivals ({len(arrivals)})**")
                st.caption("Heard in the fortnight, but not in the 30 days before.")
                if arrivals.empty:
                    st.info("No new arrivals this fortnight.")
                else:
                    show_table(
                        arrivals.assign(first=arrivals["first"].dt.strftime("%d %b"))[
                            ["Com_Name", "first", "detections", "note"]],
                        hide_index=True, width="stretch",
                        column_config={"Com_Name": "Species", "first": "First heard",
                                       "detections": "Detections", "note": ""},
                    )
            with cg_r:
                st.markdown(f"**Gone quiet ({len(gone_quiet)})**")
                st.caption("Heard on 5+ days in the 30 days before, but not at all this fortnight.")
                if gone_quiet.empty:
                    st.info("None of the regulars have gone quiet.")
                else:
                    show_table(
                        gone_quiet.assign(last=gone_quiet["last"].dt.strftime("%d %b"))[
                            ["Com_Name", "last", "days"]],
                        hide_index=True, width="stretch",
                        column_config={"Com_Name": "Species", "last": "Last heard",
                                       "days": st.column_config.NumberColumn(
                                           "Days heard before", format="%d")},
                    )

            st.divider()
            # ── Unusual this week ──
            st.markdown("**Unusual this week**")
            uw_intro = (f"Species much busier or quieter in the 7 days to {daily_window_end:%a %d %b} than in the "
                        "4 weeks before, counting only days the recorder was running.")
            up_days = recorder_days(*db_signature)
            running = set(up_days.loc[up_days["status"] == "Recording", "date"].dt.date)
            uw = unusual_this_week(
                daily_base.dropna(subset=["timestamp"]).assign(date=lambda d: d["timestamp"].dt.date)
                .groupby(["date", "Com_Name"]).size().reset_index(name="n"),
                running, daily_window_end)
            uw_all = uw[uw["Species"] == "All birds"] if len(uw) else uw
            if len(uw_all):
                _r = float(uw_all["ratio"].iloc[0])
                uw_intro += (f" Birds overall were {abs(_r - 1):.0%} {'busier' if _r >= 1 else 'quieter'} this week, so each "
                             "species is compared after allowing for that: only those that broke from the general "
                             "pattern show up.")
            st.caption(uw_intro + " Filled dots are clear differences; hollow dots may be chance.")
            uw_spp = uw[uw["Species"] != "All birds"] if len(uw) else uw
            uw_shown = uw_spp[uw_spp["evidence"] != "No clear difference"] if len(uw_spp) else uw_spp
            if uw.empty:
                st.info("Not enough recording days in the last five weeks to compare.")
            elif uw_shown.empty:
                st.info("No species is clearly busier or quieter than in the previous four weeks.")
            else:
                effect_dot_plot(uw_shown, uw.iloc[0:0],
                                "Activity this week vs the 4 weeks before, compared with birds overall",
                                key="unusual_week_chart", more="Busier", less="Quieter")
            if len(uw_spp):
                with st.expander(f"All {len(uw_spp)} species compared"):
                    effect_table(uw_spp)
                    st.caption("Method: Data Quality → Methods, section 4.")

            st.divider()
            # ── News feed ──
            st.markdown('<div class="news-feed-title">Headlines</div>', unsafe_allow_html=True)
            garden_events = load_garden_events()
            news_insights = build_news_insights(
                daily_base,
                daily_view,
                daily_window_start,
                daily_window_end,
                garden_events,
                weather_daily,
            )

            visible_news_insights = select_visible_news_insights(news_insights)
            visible_news_keys = {insight_key(insight) for insight in visible_news_insights}
            if visible_news_insights:
                for insight_idx, insight in enumerate(visible_news_insights):
                    render_news_insight(
                        insight,
                        daily_base,
                        daily_view,
                        daily_window_start,
                        daily_window_end,
                        weather_daily,
                        index=insight_idx,
                    )
            else:
                st.info("No major changes detected for this period.")

            hidden_news_insights = [
                insight for insight in news_insights
                if insight_key(insight) not in visible_news_keys
            ]
            if hidden_news_insights:
                with st.expander(f"{len(hidden_news_insights)} more headlines"):
                    show_table(
                        pd.DataFrame(
                            [{"Headline": i["headline"], "Detail": i["detail"]} for i in hidden_news_insights]
                        ),
                        hide_index=True,
                        width="stretch",
                    )


# ── Trends ──────────────────────────────────────────────────────────────────
elif page == "Trends":
    tr_df = filtered.dropna(subset=["timestamp"]).copy(deep=False)
    if not tr_df.empty:
        tr_df["year"] = tr_df["timestamp"].dt.year.astype(int)
        tr_years = sorted(tr_df["year"].unique())
        multi_year = len(tr_years) >= 2

        tr_days = tr_df["timestamp"].dt.date.nunique()
        summary_row([
            ("Detections", f"{len(tr_df):,}", None),
            ("Species", f"{tr_df['Com_Name'].nunique():,}", None),
            ("Days recorded", f"{tr_days:,}", "Days with at least one detection in the chosen period."),
            ("Per day", f"{len(tr_df) / max(tr_days, 1):,.0f}", "Average detections on a recorded day."),
        ])

    tr_view = page_tabs("trends", {
        "Activity": (":material/show_chart:", "How busy the garden has been, week by week"),
        "Year list": (":material/format_list_numbered:", "Species added through each year"),
        "Weather": (":material/partly_cloudy_day:", "How temperature, rain and wind affect activity"),
    })

    if tr_view == "Weather":
        w_df = filtered.dropna(subset=["timestamp"]).copy(deep=False)
        weather_hourly = weather_daily = None
        if not w_df.empty:
            weather_hourly, weather_daily = fetch_weather(
                float(w_df["Lat"].mode().iloc[0]), float(w_df["Lon"].mode().iloc[0]),
                w_df["timestamp"].min().strftime("%Y-%m-%d"), w_df["timestamp"].max().strftime("%Y-%m-%d"),
            )
        if w_df.empty:
            st.info("No detection data available for weather analysis.")
        elif weather_daily is None:
            st.error("Could not fetch weather data from Open-Meteo.")
        else:
            w_df["date"] = w_df["timestamp"].dt.date
            daily_merged = (
                w_df.groupby("date")
                .agg(det_count=("Com_Name", "size"), species_count=("Com_Name", "nunique"))
                .reset_index()
                .merge(weather_daily, on="date", how="inner")
            )
            w_measure = st.radio("Measure", ["Detections", "Species"], horizontal=True, key="w_measure",
                                 help="Compare weather with the number of detections, or with how many "
                                      "different species were recorded, per day.")
            m_col = "det_count" if w_measure == "Detections" else "species_count"
            m_label = "Detections per day" if w_measure == "Detections" else "Species per day"
            st.caption("Each comparison uses whole days: that day's weather against that day's birds.")

            def with_trend(fig, x_col):
                mask = daily_merged[x_col].notna()
                if mask.sum() > 2:
                    z = np.polyfit(daily_merged.loc[mask, x_col], daily_merged.loc[mask, m_col], 1)
                    xs = np.linspace(daily_merged[x_col].min(), daily_merged[x_col].max(), 50)
                    fig.add_scatter(x=xs, y=np.polyval(z, xs), mode="lines", name="Trend",
                                    line=dict(color=PRIMARY, width=2, dash="dash"))
                return fig

            # ── Temperature ──
            st.subheader("Temperature")
            fig = px.scatter(
                daily_merged, x="temp_max", y=m_col, color="precip_sum",
                color_continuous_scale=[[0, "#f5f3ee"], [0.5, "#6a90b0"], [1, "#4a5c70"]],
                labels={"temp_max": "Day's high (°C)", m_col: m_label, "precip_sum": "Rain (mm)"},
                hover_data={"date": True},
            )
            fig.update_traces(marker=dict(size=8, opacity=0.7, line=dict(width=0.5, color="#1a2416")),
                              selector=dict(mode="markers"))
            fig.update_layout(height=360)
            st.plotly_chart(style_fig(with_trend(fig, "temp_max")), width="stretch")

            st.divider()

            # ── Rain ──
            st.subheader("Rain")
            rain_thresh = st.slider("Count a day as rainy from (mm)", 0.0, 10.0, 1.0, 0.5, key="w_rain_thresh")
            daily_merged["day_type"] = np.where(daily_merged["precip_sum"] >= rain_thresh, "Rainy", "Dry")
            by_type = daily_merged.groupby("day_type")[m_col].agg(["mean", "size"])
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Rainy days", f"{int(by_type['size'].get('Rainy', 0)):,}")
            r2.metric("Dry days", f"{int(by_type['size'].get('Dry', 0)):,}")
            r3.metric(f"{w_measure} on rainy days",
                      f"{by_type['mean'].get('Rainy', float('nan')):,.0f}" if "Rainy" in by_type.index else "—")
            r4.metric(f"{w_measure} on dry days",
                      f"{by_type['mean'].get('Dry', float('nan')):,.0f}" if "Dry" in by_type.index else "—")

            rainy_dates = set(daily_merged.loc[daily_merged["day_type"] == "Rainy", "date"])
            dry_dates = set(daily_merged.loc[daily_merged["day_type"] == "Dry", "date"])
            w_df["day_type"] = np.where(w_df["date"].isin(rainy_dates), "Rainy",
                                        np.where(w_df["date"].isin(dry_dates), "Dry", None))
            profile = (
                w_df.dropna(subset=["day_type"]).groupby(["day_type", "hour"]).size()
                .unstack(fill_value=0).reindex(columns=range(24), fill_value=0)
            )
            profile = profile.div(
                pd.Series({"Rainy": max(len(rainy_dates), 1), "Dry": max(len(dry_dates), 1)}).reindex(profile.index),
                axis=0,
            )
            long = profile.reset_index().melt(id_vars="day_type", var_name="hour", value_name="per_day")
            fig = px.line(long, x="hour", y="per_day", color="day_type", markers=True,
                          color_discrete_map={"Rainy": SECONDARY, "Dry": TERTIARY},
                          labels={"hour": "Hour of day", "per_day": "Detections per day", "day_type": ""},
                          title="Hour by hour: rainy vs dry days")
            fig.update_traces(line=dict(width=2), marker=dict(size=5))
            fig.update_layout(xaxis=dict(dtick=2), height=320)
            st.plotly_chart(style_fig(fig), width="stretch")

            st.divider()

            # ── Wind ──
            st.subheader("Wind")
            wind_labels = ["Calm (0–10)", "Light (10–20)", "Moderate (20–30)", "Strong (30+)"]
            daily_merged["wind_bracket"] = pd.cut(daily_merged["wind_max"], bins=[0, 10, 20, 30, 1000],
                                                  labels=wind_labels, right=False)
            wind_agg = (
                daily_merged.groupby("wind_bracket", observed=True)
                .agg(value=(m_col, "mean"), days=("date", "count")).reset_index()
            )
            fig = px.bar(wind_agg, x="wind_bracket", y="value", text="days",
                         labels={"wind_bracket": "Day's strongest wind (km/h)", "value": m_label})
            fig.update_traces(marker_color=PRIMARY, marker_line_width=0,
                              texttemplate="%{text} days", textposition="outside")
            fig.update_layout(height=320)
            st.plotly_chart(style_fig(fig), width="stretch")

            # ── Which species respond to the weather ──
            st.divider()
            st.subheader("Which species respond to the weather")
            wx_choice = st.radio("Weather", list(WEATHER_EFFECT_VARS), horizontal=True, key="w_sp_var")
            wx_col, wx_high, wx_low = WEATHER_EFFECT_VARS[wx_choice]
            if wx_choice == "Rain":
                wx_low = f"dry days (under {rain_thresh:g} mm)"
                wx_high = f"rainy days ({rain_thresh:g} mm or more)"
            st.caption(
                f"Each species' activity on {wx_high} compared with {wx_low}, within the same month, so the "
                "time of year doesn't count as weather. A species needs to be heard on 20+ days to be included. "
                "**Filled dots** are clear differences, still significant after allowing for testing many "
                "species at once; **hollow dots** are possible differences that may be chance. Wind and rain "
                "also make birds harder to hear, so compare each species with the *All birds* line."
            )
            day_counts = w_df.groupby(["date", "Com_Name"]).size().reset_index(name="n")
            effects = species_weather_effects(
                day_counts, weather_daily[["date", "temp_max", "precip_sum", "wind_max"]],
                wx_col, rain_thresh)
            if effects.empty:
                st.info("Not enough days to compare yet. Choose a longer period in the sidebar "
                        "(All time works best).")
            else:
                all_birds = effects[effects["Species"] == "All birds"]
                spp = effects[effects["Species"] != "All birds"]
                shown = spp[spp["evidence"] != "No clear difference"]
                if shown.empty:
                    st.info(f"No species is clearly more or less active on {wx_high} in this period.")
                else:
                    effect_dot_plot(shown, all_birds, f"Activity on {wx_high} vs {wx_low}",
                                    key=f"w_sp_chart_{wx_choice}")
                with st.expander(f"All {len(spp)} species tested"):
                    effect_table(spp)
                    st.caption("Method: Data Quality → Methods, section 7.")
    elif tr_df.empty:
        st.info("No detections match the current filters.")
    elif tr_view == "Year list":
        # ── Year list ──
        st.subheader("Year list")
        st.caption("How many different species have been recorded so far each year. The shaded band is an "
                   "estimate of how many species are detectable here in total, so the gap shows how many "
                   "are probably still to find.")
        tr_df["doy"] = tr_df["timestamp"].dt.dayofyear
        first_seen = (
            tr_df.groupby(["year", "Com_Name"])["timestamp"].min().reset_index(name="First seen")
        )
        first_year_ever = first_seen.groupby("Com_Name")["year"].transform("min")
        first_seen["New to the garden"] = first_seen["year"] == first_year_ever
        first_seen["doy"] = first_seen["First seen"].dt.dayofyear

        latest_year = tr_years[-1]
        latest = first_seen[first_seen["year"] == latest_year]
        yr_rows = tr_df[tr_df["year"] == latest_year]
        _, chao_est, chao_lo, chao_hi = chao2_estimate(
            yr_rows.groupby("Com_Name")["timestamp"].apply(lambda t: t.dt.date.nunique()).to_numpy(),
            yr_rows["timestamp"].dt.date.nunique())
        to_find = max(0, round(chao_est) - len(latest))
        m1, m2, m3 = st.columns(3)
        m1.metric(f"Species in {latest_year}", f"{len(latest):,}")
        m2.metric("Estimated detectable here", f"{chao_est:,.0f}",
                  help=f"95% range {chao_lo:,.0f}–{chao_hi:,.0f}. Estimated from how many species were heard "
                       "on only one or two days (Chao2; see Data Quality → Methods). Many species heard "
                       "only once or twice suggests more are still to be found.")
        m3.metric("Probably still to find", f"{to_find:,}",
                  help=f"Estimated detectable minus recorded so far (95% range "
                       f"{max(0, round(chao_lo) - len(latest)):,}–{max(0, round(chao_hi) - len(latest)):,}).")
        if multi_year:
            st.caption(f"{int(latest['New to the garden'].sum()):,} of {latest_year}'s species are new to the "
                       "garden (never recorded in an earlier year).")
        if detection_filter == "all":
            st.warning("The estimate counts species heard on just one or two days, so misidentifications inflate "
                       "it. With 'Everything BirdNET recorded' selected under Filter birds it will be too "
                       "high; 'Verified' gives a fairer figure.")

        curve_rows = []
        for yr in tr_years:
            doys = np.sort(first_seen.loc[first_seen["year"] == yr, "doy"].to_numpy())
            # Start the line when recording began that year, not on 1 January.
            for d in range(int(doys[0]), 367):
                curve_rows.append({"Year": str(yr), "Day of year": d,
                                   "Species": int(np.searchsorted(doys, d, side="right"))})
        curve = pd.DataFrame(curve_rows)
        # Don't draw the current year's line past today.
        today = datetime.date.today()
        curve = curve[~((curve["Year"] == str(today.year)) & (curve["Day of year"] > today.timetuple().tm_yday))]
        fig = px.line(curve, x="Day of year", y="Species", color="Year",
                      color_discrete_sequence=NATURE_PALETTE)
        fig.update_traces(line=dict(width=2.5))
        if chao_est > len(latest):
            # Where the list is heading: the estimated total and its 95% range.
            fig.add_hrect(y0=chao_lo, y1=chao_hi, fillcolor=NEWS_BAND, line_width=0, layer="below")
            fig.add_hline(y=chao_est, line=dict(color=NEWS_TYPICAL, width=1.5, dash="dash"),
                          annotation_text=f"estimated detectable: {chao_est:,.0f} ({chao_lo:,.0f}–{chao_hi:,.0f})",
                          annotation_position="top left", annotation_font_size=11)
            fig.update_yaxes(range=[0, chao_hi * 1.08])  # shapes don't widen the axis by themselves
        fig.update_layout(
            height=320, showlegend=multi_year,
            xaxis=dict(tickmode="array",
                       tickvals=[1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335],
                       ticktext=list(MONTH_LABELS.values()), title=""),
        )
        st.plotly_chart(style_fig(fig), width="stretch")

        with st.expander(f"First sighting of each species in {latest_year}"):
            table = latest.sort_values("First seen")[["Com_Name", "First seen", "New to the garden"]]
            table = table.merge(species_catalog[["Com_Name", "Conservation"]].drop_duplicates("Com_Name").astype(
                {"Com_Name": "object"}), on="Com_Name", how="left")
            table = table.rename(columns={"Com_Name": "Species"})
            table["First seen"] = table["First seen"].dt.strftime("%d %b %Y")
            if not multi_year:
                table = table.drop(columns="New to the garden")
            show_table(table, hide_index=True, width="stretch")

    else:
        ctrl1, ctrl2 = st.columns([1, 1])
        with ctrl1:
            tr_res = st.radio("Group by", ["Week", "Month"], horizontal=True, key="trends_res")
        compare_years = False
        if multi_year:
            with ctrl2:
                compare_years = st.toggle(
                    "Compare years", value=False, key="trends_compare_years",
                    help="Overlay each year on the same January–December axis.",
                )
        freq = "W" if tr_res == "Week" else "M"
        tr_df["period"] = tr_df["timestamp"].dt.to_period(freq).dt.start_time
        # Position within the year, used when comparing years.
        tr_df["season_pos"] = tr_df["week"] if tr_res == "Week" else tr_df["month"]
        season_axis = (
            dict(title="Week of year", dtick=4)
            if tr_res == "Week"
            else dict(title="Month", tickmode="array",
                      tickvals=list(MONTH_LABELS.keys()), ticktext=list(MONTH_LABELS.values()))
        )
        unit = tr_res.lower()

        # ── Activity over time ──
        st.subheader("Activity over time")
        tr_metric = st.radio(
            "Show", ["Detections", "Species"], horizontal=True, key="trends_metric",
            label_visibility="collapsed",
        )

        def agg_metric(df, cols):
            if tr_metric == "Species":
                return df.groupby(cols)["Com_Name"].nunique().reset_index(name="Value")
            return df.groupby(cols).size().reset_index(name="Value")

        y_label = f"Species per {unit}" if tr_metric == "Species" else f"Detections per {unit}"
        if compare_years:
            act = agg_metric(tr_df, ["year", "season_pos"])
            act["Year"] = act["year"].astype(str)
            fig = px.line(act, x="season_pos", y="Value", color="Year", markers=True,
                          labels={"Value": y_label}, color_discrete_sequence=NATURE_PALETTE)
            fig.update_layout(xaxis=season_axis)
        else:
            act = agg_metric(tr_df, ["period"])
            # The current week/month isn't over yet, so its total would look like a drop.
            current_period = pd.Timestamp.today().to_period(freq).start_time
            act = act[act["period"] < current_period]
            fig = px.area(act, x="period", y="Value", labels={"period": "", "Value": y_label})
            fig.update_traces(line=dict(color=PRIMARY, width=2), fillcolor="rgba(61,107,68,0.14)",
                              mode="lines+markers", marker=dict(size=5, color=PRIMARY))
        fig.update_layout(height=340)
        st.plotly_chart(style_fig(fig), width="stretch")

        if multi_year and not compare_years:
            yearly = agg_metric(tr_df, ["year"])
            cols = st.columns(min(len(yearly), 6))
            for col, (_, row) in zip(cols, yearly.tail(6).iterrows()):
                col.metric(f"{tr_metric} in {int(row['year'])}", f"{int(row['Value']):,}")

        st.divider()

        # ── Most common species ──
        st.subheader("Most common species")
        top_colour = colour_by_control("top_colour_by")
        top = tr_df["Com_Name"].value_counts().head(20).rename_axis("Species").reset_index(name="Detections")
        top["Species"] = top["Species"].astype(str)
        attrs = species_attributes(top["Species"])
        top["About"] = species_hover_lines(attrs)
        top = top.sort_values("Detections")
        if top_colour == "None":
            fig = px.bar(top, x="Detections", y="Species", orientation="h", custom_data=["About"],
                         color="Detections", color_continuous_scale=[[0, "#a3c47a"], [1, "#2d5233"]],
                         labels={"Species": ""})
            fig.update_coloraxes(showscale=False)
        else:
            top[top_colour] = top["Species"].map(attrs[top_colour])
            cmap, cat_order = attribute_colours(top_colour, top[top_colour])
            fig = px.bar(top, x="Detections", y="Species", orientation="h", custom_data=["About"],
                         color=top_colour, color_discrete_map=cmap, category_orders={top_colour: cat_order},
                         labels={"Species": ""})
            fig.update_yaxes(categoryorder="array", categoryarray=list(top["Species"]))
            fig.update_layout(legend=dict(title=top_colour))
        fig.update_traces(marker_line_width=0,
                          hovertemplate="<b>%{y}</b><br>%{x:,} detections<br>%{customdata[0]}<extra></extra>")
        fig.update_layout(height=max(360, len(top) * 24 + 60))
        st.plotly_chart(style_fig(fig), width="stretch")
        if top_colour == "Conservation":
            conservation_key()


# ── Daily Rhythms ───────────────────────────────────────────────────────────
elif page == "Daily Rhythms":
    rh_all = filtered.dropna(subset=["timestamp"])
    if not rh_all.empty:
        rh_days = rh_all.groupby(rh_all["timestamp"].dt.date)["timestamp"].agg(["min", "max"])
        first_min = rh_days["min"].dt.hour * 60 + rh_days["min"].dt.minute
        span_hours = (rh_days["max"] - rh_days["min"]).dt.total_seconds() / 3600
        busiest = rh_all.groupby(rh_all["timestamp"].dt.hour).size().idxmax()
        summary_row([
            ("Busiest hour", f"{busiest:02d}:00–{(busiest + 1) % 24:02d}:00", "The hour with the most detections overall."),
            ("Dawn chorus starts", clock(first_min.median()),
             "Typical time of the first detection each day (the median across all days)."),
            ("Active hours", f"{span_hours.median():.1f} h",
             "Typical time between the first and last detection each day."),
        ])
    rh_view = page_tabs("rhythms", {
        "Time of day": (":material/schedule:", "When in the day birds are busiest"),
        "Dawn chorus": (":material/wb_twilight:", "When singing starts each morning"),
    })

    if rh_view == "Time of day":
        st.subheader("Activity through the day")
        tc1, tc2, tc3 = st.columns([1.2, 1, 1], gap="large")
        with tc1:
            tod_split = st.radio("Split by", ["Total", "Species", "Status", "Conservation"], horizontal=True,
                                 key="tod_split",
                                 help="Conservation: UK Birds of Conservation Concern list (BoCC5).")
        with tc2:
            tod_share = st.radio(
                "Show as", ["Per day", "% share"], horizontal=True, key="tod_show_as",
                disabled=tod_split == "Total",
                help="'Per day' is the average number of detections in each hour. "
                     "'% share' shows what proportion of each hour's detections each group made up.",
            ) == "% share"
        with tc3:
            tod_compare = st.selectbox("Compare", ["Nothing", "Two months", "Two seasons"], key="tod_compare")

        TOD_TOP_N = 12
        if tod_compare == "Nothing":
            tod_base = filtered.dropna(subset=["timestamp"])
        else:
            # Comparisons pick their own months/seasons, so ignore the sidebar's.
            tod_base = _filtered_pre_season_month.dropna(subset=["timestamp"])
        tod_top_species = tod_base["Com_Name"].value_counts().head(TOD_TOP_N).index.tolist()
        tod_colors = {sp: NATURE_PALETTE[i % len(NATURE_PALETTE)] for i, sp in enumerate(tod_top_species)}
        tod_colors["Other species"] = "#c9c7bd"

        def tod_chart(data, title):
            if data.empty:
                st.info("No detections for this selection.")
                return
            n_days = max(data["timestamp"].dt.date.nunique(), 1)
            if tod_split == "Total":
                hourly = data.groupby("hour").size().reindex(range(24), fill_value=0) / n_days
                fig = px.bar(x=hourly.index, y=hourly.values,
                             labels={"x": "Hour of day", "y": "Detections per day"})
                fig.update_traces(marker_color=PRIMARY, marker_line_width=0,
                                  hovertemplate="%{x}:00 — %{y:.1f} per day<extra></extra>")
            else:
                if tod_split == "Species":
                    group = data["Com_Name"].where(data["Com_Name"].isin(tod_top_species), "Other species")
                    order = [sp for sp in tod_top_species if sp in set(group)] + ["Other species"]
                    cmap, legend_title = tod_colors, "Species"
                elif tod_split == "Conservation":
                    group = data["Conservation"].astype(str)
                    order = [c for c in CONSERVATION_ORDER if c in set(group)]
                    cmap, legend_title = CONSERVATION_COLORS, "Conservation"
                else:
                    group = data["UK_Status"].astype(str)
                    order = group.value_counts().index.tolist()
                    cmap, legend_title = status_color_map(order), "UK status"
                grid = (
                    data.assign(group=group).groupby(["hour", "group"]).size()
                    .unstack(fill_value=0).reindex(index=range(24), fill_value=0)
                )
                values = grid.div(grid.sum(axis=1).replace(0, np.nan), axis=0) * 100 if tod_share else grid / n_days
                long = values.reset_index().melt(id_vars="hour", var_name="group", value_name="value").fillna(0)
                y_label = "% of detections" if tod_share else "Detections per day"
                fig = px.bar(long, x="hour", y="value", color="group", color_discrete_map=cmap,
                             category_orders={"group": order},
                             labels={"hour": "Hour of day", "value": y_label, "group": legend_title})
                fig.update_layout(barmode="stack")
                fig.update_traces(marker_line_width=0)
            if title:
                fig.update_layout(title=title)
            fig.update_layout(xaxis=dict(dtick=2, range=[-0.5, 23.5]), height=360, bargap=0.1)
            st.plotly_chart(style_fig(fig), width="stretch")

        if tod_split == "Conservation":
            conservation_key()
        if tod_compare == "Two months":
            a_col, b_col = st.columns(2, gap="large")
            month_a = a_col.selectbox("Month A", month_names_list, index=5, key="tod_month_a")
            month_b = b_col.selectbox("Month B", month_names_list, index=10, key="tod_month_b")
            with a_col:
                tod_chart(tod_base[tod_base["month_num"] == month_num_by_name[month_a]], month_a)
            with b_col:
                tod_chart(tod_base[tod_base["month_num"] == month_num_by_name[month_b]], month_b)
        elif tod_compare == "Two seasons":
            seasons_opts = ["Spring", "Summer", "Autumn", "Winter"]
            a_col, b_col = st.columns(2, gap="large")
            season_a = a_col.selectbox("Season A", seasons_opts, index=1, key="tod_season_a")
            season_b = b_col.selectbox("Season B", seasons_opts, index=2, key="tod_season_b")
            with a_col:
                tod_chart(tod_base[tod_base["season"] == season_a], season_a)
            with b_col:
                tod_chart(tod_base[tod_base["season"] == season_b], season_b)
        else:
            tod_chart(tod_base, None)

        st.divider()
        st.subheader("Daily pattern through the year")
        st.caption("Average detections per day in each hour, by month. Shows how the active part of the day "
                   "stretches and shrinks with the seasons.")
        hm = filtered.dropna(subset=["timestamp"])
        if hm.empty:
            st.info("No detections for the current filters.")
        else:
            days_per_month = hm.groupby("month")["timestamp"].apply(lambda t: t.dt.date.nunique())
            grid = (
                hm.groupby(["month", "hour"]).size().unstack(fill_value=0)
                .reindex(index=range(1, 13), columns=range(24), fill_value=0)
            )
            grid = grid.div(days_per_month.reindex(range(1, 13)), axis=0)
            months_present = [m for m in range(1, 13) if m in days_per_month.index]
            grid = grid.loc[months_present]
            fig = px.imshow(
                grid.values, x=list(range(24)), y=[MONTH_LABELS[m] for m in months_present],
                color_continuous_scale=HEATMAP_SCALE, aspect="auto",
                labels={"x": "Hour of day", "y": "", "color": "Per day"},
            )
            fig.update_traces(hovertemplate="%{y}, %{x}:00 — %{z:.1f} detections per day<extra></extra>")
            fig.update_layout(xaxis=dict(dtick=1), height=max(260, 40 * len(months_present) + 80),
                              coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig), width="stretch")

        st.divider()
        st.subheader("Night-time birds")
        st.caption(
            "Species recorded in full darkness: from an hour after sunset until two hours before sunrise. "
            "Owls are genuinely nocturnal and Robins often sing under streetlights, but for most garden "
            "birds a lot of night-time detections means BirdNET is probably mistaking another sound. "
            "Those are worth checking on the Data Quality page."
        )
        nt_df = filtered.dropna(subset=["timestamp"])
        nt_sun = sun_times_for(nt_df)
        if nt_df.empty:
            st.info("No detections for the current filters.")
        else:
            nt = nt_df[["timestamp", "Com_Name", "UK_Status", "Diet", "Conservation"]].assign(date=nt_df["timestamp"].dt.date)
            if nt_sun is not None:
                # Darkness either side of midnight: compare with that day's and the next day's sun times.
                nt = nt.merge(nt_sun, on="date", how="left")
                dusk = nt["sunset_local"] + pd.Timedelta(hours=1)
                predawn = nt["sunrise_local"] - pd.Timedelta(hours=2)
                nt["night"] = (nt["timestamp"] >= dusk) | (nt["timestamp"] <= predawn)
                nt.loc[nt["sunrise_local"].isna(), "night"] = nt["timestamp"].dt.hour.isin([23, 0, 1, 2])
            else:
                nt["night"] = nt["timestamp"].dt.hour.isin([23, 0, 1, 2])
                st.caption("Sunrise times weren't available, so night is taken as 23:00–03:00.")
            night_tbl = (
                nt.groupby("Com_Name")
                .agg(Night=("night", "sum"), Total=("night", "size"),
                     Status=("UK_Status", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                     Diet=("Diet", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                     Conservation=("Conservation", lambda x: x.mode().iloc[0] if len(x.mode()) else ""))
                .query("Night >= 5")
            )
            if night_tbl.empty:
                st.info("No species with five or more night-time detections.")
            else:
                night_tbl["Share"] = night_tbl["Night"] / night_tbl["Total"]
                night_tbl = night_tbl.sort_values(["Share", "Night"], ascending=False).reset_index()
                show_table(
                    night_tbl[["Com_Name", "Status", "Diet", "Conservation", "Night", "Total", "Share"]],
                    hide_index=True, width="stretch",
                    height=min(38 * len(night_tbl) + 40, 420),
                    column_config={
                        "Com_Name": "Species",
                        "Night": st.column_config.NumberColumn("Night detections", format="%d"),
                        "Total": st.column_config.NumberColumn("All detections", format="%d"),
                        "Share": st.column_config.ProgressColumn(
                            "Share at night", format="percent", min_value=0, max_value=1),
                    },
                )

    elif rh_view == "Dawn chorus":

        # ── Dawn chorus order ──
        st.subheader("Who sings first")
        st.caption(
            "The order species usually join the dawn chorus, measured from sunrise on each morning they "
            "were heard. Dots show the typical (median) start; bars show the middle half of mornings."
        )
        do_df = filtered.dropna(subset=["timestamp"])
        do_sun = sun_times_for(do_df)
        if do_df.empty or do_sun is None:
            st.info("Sunrise times aren't available for the current filters.")
        else:
            firsts = (
                do_df.assign(date=do_df["timestamp"].dt.date)
                .groupby(["date", "Com_Name"])["timestamp"].min().reset_index()
                .merge(do_sun, on="date", how="inner")
            )
            firsts["offset"] = (firsts["timestamp"] - firsts["sunrise_local"]).dt.total_seconds() / 60
            # Only first songs within the dawn window count towards the chorus.
            firsts = firsts[firsts["offset"].between(-120, 180)]
            n_mornings = firsts["date"].nunique()
            min_mornings = max(5, int(n_mornings * 0.05))
            order = (
                firsts.groupby("Com_Name")["offset"]
                .agg(median="median", q25=lambda x: x.quantile(0.25), q75=lambda x: x.quantile(0.75), mornings="size")
                .query("mornings >= @min_mornings")
                .sort_values("median")
            )
            if order.empty:
                st.info("Not enough mornings recorded yet to work out a dawn chorus order.")
            else:
                do_n = st.slider("Number of species", 5, min(40, len(order)), min(20, len(order)),
                                 key="dawn_order_n") if len(order) > 5 else len(order)
                order = order.head(do_n).iloc[::-1]  # earliest at the top

                def offset_text(m):
                    m = int(round(m))
                    return "at sunrise" if m == 0 else f"{abs(m)} min {'before' if m < 0 else 'after'} sunrise"

                dawn_colour = colour_by_control("dawn_colour_by")
                d_attrs = species_attributes(order.index)
                about = species_hover_lines(d_attrs)
                hover = [f"<b>{sp}</b><br>Usually starts {offset_text(r['median'])}<br>"
                         f"Heard at dawn on {int(r['mornings'])} mornings<br>{about[i]}"
                         for i, (sp, r) in enumerate(order.iterrows())]
                fig = go.Figure()
                fig.add_trace(go.Bar(
                    y=order.index, x=order["q75"] - order["q25"], base=order["q25"], orientation="h",
                    marker=dict(color="rgba(196,122,90,0.25)"), hoverinfo="skip", showlegend=False,
                ))
                if dawn_colour == "None":
                    fig.add_trace(go.Scatter(
                        y=order.index, x=order["median"], mode="markers",
                        marker=dict(size=11, color="#c47a5a", line=dict(width=1, color="#1a2416")),
                        hovertext=hover, hoverinfo="text", showlegend=False,
                    ))
                else:
                    vals = d_attrs[dawn_colour]
                    cmap, cat_order = attribute_colours(dawn_colour, vals)
                    hover_s = pd.Series(hover, index=order.index)
                    for cat in cat_order:
                        idx = vals.index[vals == cat]
                        fig.add_trace(go.Scatter(
                            y=list(idx), x=order.loc[idx, "median"], mode="markers", name=cat,
                            marker=dict(size=11, color=cmap.get(cat, "#8c9c8c"), line=dict(width=1, color="#1a2416")),
                            hovertext=list(hover_s[idx]), hoverinfo="text",
                        ))
                    fig.update_yaxes(categoryorder="array", categoryarray=list(order.index))
                    fig.update_layout(legend=dict(title=dawn_colour, orientation="h", y=1.06, x=0))
                fig.add_vline(x=0, line_dash="dot", line_color="#b8862f", line_width=1.5,
                              annotation_text="Sunrise", annotation_position="top")
                fig.update_layout(
                    height=max(320, len(order) * 26 + 80), bargap=0.45,
                    xaxis=dict(title="Minutes before (−) or after (+) sunrise", zeroline=False),
                    yaxis=dict(title=""),
                )
                st.plotly_chart(style_fig(fig), width="stretch")
                st.caption(f"Based on {n_mornings} mornings. Species are included once heard at dawn "
                           f"on at least {min_mornings} mornings.")

        st.divider()

        # ── Dawn Chorus Tracker ──
        st.subheader("Dawn Chorus Tracker")
        dc_c1, dc_c2 = st.columns(2, gap="large")
        with dc_c1:
            dc_topn = st.slider("Top N species", 5, 20, 12, key="dc_topn")
        with dc_c2:
            dc_time_mode = st.radio("Time format", ["Local (GMT/BST)", "UTC"], horizontal=True, key="dc_time_mode")

        dc_df = filtered.dropna(subset=["timestamp"]).copy(deep=False)
        dc_df = dc_df[(dc_df["hour"] >= 3) & (dc_df["hour"] <= 10)]

        if len(dc_df) == 0:
            st.info("No detections in the dawn window (03:00-10:00) for current filters.")
        else:
            top_dawn = dc_df["Com_Name"].value_counts().head(dc_topn).index.tolist()
            dc_df = dc_df[dc_df["Com_Name"].isin(top_dawn)].copy(deep=False)
            dc_df["date"] = dc_df["timestamp"].dt.date

            # Open-Meteo sunrise is in GMT (smooth). Detections are in local time.
            # In UTC mode: convert detections local→UTC so both align with sunrise.
            # In local mode: use raw detection hours; shift sunrise by +1 during BST.
            use_utc = dc_time_mode == "UTC"
            if use_utc:
                dc_df["decimal_hour"] = to_utc_hour(dc_df["timestamp"])
                hour_label = "Hour (UTC)"
            else:
                dc_df["decimal_hour"] = dc_df["timestamp"].dt.hour + dc_df["timestamp"].dt.minute / 60.0
                hour_label = "Hour (local)"

            earliest = (
                dc_df.groupby(["date", "Com_Name"])["decimal_hour"]
                .min()
                .reset_index(name="Earliest_Hour")
            )

            color_map = {
                sp: NATURE_PALETTE[i % len(NATURE_PALETTE)]
                for i, sp in enumerate(top_dawn)
            }
            fig = px.scatter(
                earliest, x="date", y="Earliest_Hour",
                color="Com_Name",
                title="Earliest Detection by Day (Dawn Window)",
                labels={"date": "Date", "Earliest_Hour": hour_label, "Com_Name": "Species"},
                color_discrete_map=color_map,
            )
            fig.update_traces(marker=dict(size=5, opacity=0.7))

            # Always show sunrise
            w_lat = float(dc_df["Lat"].mode().iloc[0])
            w_lon = float(dc_df["Lon"].mode().iloc[0])
            w_start = dc_df["timestamp"].min().strftime("%Y-%m-%d")
            w_end = dc_df["timestamp"].max().strftime("%Y-%m-%d")
            _, sunrise_daily = fetch_weather(w_lat, w_lon, w_start, w_end)
            if sunrise_daily is not None and "sunrise" in sunrise_daily.columns:
                sunrise_daily = sunrise_daily.copy(deep=False)
                sr = sunrise_daily["sunrise_utc" if use_utc else "sunrise_local"]
                sunrise_daily["sunrise_hour"] = sr.dt.hour + sr.dt.minute / 60.0
                fig.add_scatter(
                    x=sunrise_daily["date"], y=sunrise_daily["sunrise_hour"],
                    mode="lines", line=dict(color="#c47a5a", width=2.5, dash="dash"),
                    name="Sunrise", showlegend=True,
                )

            st.plotly_chart(style_fig(fig), width="stretch")

        st.divider()

        # ── First Detection vs Sunrise ──
        st.subheader("First Detection vs Sunrise")

        fds_df = filtered.dropna(subset=["timestamp"]).copy(deep=False)
        fds_df = fds_df[(fds_df["hour"] >= 3) & (fds_df["hour"] <= 10)].copy(deep=False)

        if len(fds_df) == 0:
            st.info("No dawn detections (03:00-10:00) in the current filters.")
        else:
            fds_df["date"] = fds_df["timestamp"].dt.date

            # Reuse the same time mode from the dawn chorus tracker
            fds_utc = dc_time_mode == "UTC"

            # Earliest detection per day
            fds_earliest = (
                fds_df.groupby("date")["timestamp"]
                .min()
                .reset_index(name="earliest_detection")
            )
            if fds_utc:
                fds_earliest["earliest_hour"] = to_utc_hour(fds_earliest["earliest_detection"])
            else:
                fds_earliest["earliest_hour"] = (
                    fds_earliest["earliest_detection"].dt.hour
                    + fds_earliest["earliest_detection"].dt.minute / 60.0
                )

            # Fetch weather for sunrise data
            fds_lat = float(fds_df["Lat"].mode().iloc[0])
            fds_lon = float(fds_df["Lon"].mode().iloc[0])
            fds_start = fds_df["timestamp"].min().strftime("%Y-%m-%d")
            fds_end = fds_df["timestamp"].max().strftime("%Y-%m-%d")
            fds_weather_hourly, fds_weather_daily = fetch_weather(fds_lat, fds_lon, fds_start, fds_end)

            if fds_weather_daily is not None and "sunrise" in fds_weather_daily.columns:
                sunrise_df = fds_weather_daily[["date", "sunrise"]].copy(deep=False)
                _sr = fds_weather_daily["sunrise_utc" if fds_utc else "sunrise_local"]
                sunrise_df["sunrise_hour"] = _sr.dt.hour + _sr.dt.minute / 60.0

                # Temperature at sunrise hour
                sunrise_temps = []
                for _, row in sunrise_df.iterrows():
                    sr_row = fds_weather_daily[fds_weather_daily["date"] == row["date"]]
                    if len(sr_row):
                        sr_hour = int(sr_row.iloc[0]["sunrise"].hour)
                    else:
                        sr_hour = 6
                    match = fds_weather_hourly[
                        (fds_weather_hourly["date"] == row["date"]) & (fds_weather_hourly["hour"] == sr_hour)
                    ] if fds_weather_hourly is not None else pd.DataFrame()
                    temp = match["temperature"].iloc[0] if len(match) > 0 else None
                    sunrise_temps.append({"date": row["date"], "sunrise_hour": row["sunrise_hour"],
                                          "sunrise_temp": temp})
                sunrise_temp_df = pd.DataFrame(sunrise_temps)

                fds_merged = fds_earliest.merge(sunrise_temp_df, on="date", how="inner")
                fds_merged = fds_merged.dropna(subset=["sunrise_temp"])

                hour_suffix = "UTC" if fds_utc else "local"

                if len(fds_merged) == 0:
                    st.info("No matching weather data for dawn detections.")
                else:
                    d_l2, d_r2 = st.columns(2, gap="large")
                    with d_l2:
                        fig = px.scatter(
                            fds_merged, x="sunrise_temp", y="earliest_hour",
                            title="First Detection vs Sunrise Temperature",
                            labels={"sunrise_temp": "Temperature at sunrise (°C)",
                                    "earliest_hour": f"Earliest detection ({hour_suffix})"},
                            hover_data={"date": True},
                        )
                        fig.update_traces(marker=dict(size=8, color=PRIMARY, opacity=0.7))
                        if len(fds_merged) > 2:
                            z = np.polyfit(fds_merged["sunrise_temp"], fds_merged["earliest_hour"], 1)
                            x_range = np.linspace(fds_merged["sunrise_temp"].min(),
                                                  fds_merged["sunrise_temp"].max(), 50)
                            fig.add_scatter(x=x_range, y=np.polyval(z, x_range),
                                            mode="lines", line=dict(color=TERTIARY, width=2, dash="dash"),
                                            name="Trend", showlegend=True)
                        st.plotly_chart(style_fig(fig), width="stretch")

                    with d_r2:
                        fig = px.scatter(
                            fds_merged, x="sunrise_hour", y="earliest_hour",
                            title="First Detection vs Sunrise Time",
                            labels={"sunrise_hour": f"Sunrise ({hour_suffix})",
                                    "earliest_hour": f"Earliest detection ({hour_suffix})"},
                            hover_data={"date": True},
                        )
                        fig.update_traces(marker=dict(size=8, color=SECONDARY, opacity=0.7))
                        # Add y=x reference line
                        xy_range = [min(fds_merged["sunrise_hour"].min(), fds_merged["earliest_hour"].min()),
                                    max(fds_merged["sunrise_hour"].max(), fds_merged["earliest_hour"].max())]
                        fig.add_scatter(x=xy_range, y=xy_range,
                                        mode="lines", line=dict(color="#1a2416", width=1, dash="dot"),
                                        name="Sunrise = Detection", showlegend=True)
                        st.plotly_chart(style_fig(fig), width="stretch")
            else:
                st.info("Could not fetch sunrise data.")

# ── Data Quality ─────────────────────────────────────────────────
elif page == "Data Quality":
    summary_row([
        ("Average confidence", f"{filtered['Confidence'].mean():.2f}" if len(filtered) else "—",
         "Average BirdNET confidence of the detections shown (current filters)."),
        ("Species not on the British List", f"{review_df['Sci_Name'].nunique():,}" if len(review_df) else "0",
         "Species BirdNET named that aren't in the UK status table, which covers the whole British List. "
         "Almost always misidentifications of birds that don't occur here. Listed under Checks."),
    ])
    dq_view = page_tabs("dataquality", {
        "Calibrate": (":material/hearing:", "Measure each species' accuracy by listening to a random sample"),
        "Accuracy": (":material/verified:", "Measured accuracy and rules per species"),
        "Checks": (":material/fact_check:", "Recorder uptime, one-off detections and confidence"),
        "Methods": (":material/menu_book:", "How every figure is worked out, with sources"),
    })

    if dq_view == "Calibrate":
        cal, cal_bands = calibration_sample()
        if cal.empty:
            st.info("No calibration clips yet. The Pi adds a random sample each night after 03:45.")
        else:
            st.caption(
                "A random sample of each species' detections, spread across BirdNET's confidence range. "
                "Listen and say whether it really is the species named: the score, date and time are hidden "
                "so they can't sway you. A few minutes per species gives a measured accuracy for that species "
                "(the method of Singer et al. 2024), used to filter the dashboard later."
            )
            if st.session_state.get("calib_error"):
                st.warning(st.session_state["calib_error"])
            cal_answers = calibration_answers()
            cal["answer"] = cal["key"].map(lambda k: cal_answers.get(k, {}).get("answer"))
            cal["instead"] = cal["key"].map(lambda k: cal_answers.get(k, {}).get("instead"))
            target = 25 * max(len(cal_bands), 1)

            progress = (
                cal.groupby("Com_Name")
                .agg(sampled=("key", "size"), answered=("answer", lambda a: int(a.notna().sum())))
                .sort_values(["sampled", "answered"], ascending=False)
            )
            c1, c2, c3 = st.columns(3)
            c1.metric("Clips in the sample", f"{len(cal):,}", help="Grows each night until every species has 25 per band.")
            c2.metric("Answered", f"{int(cal['answer'].notna().sum()):,}")
            c3.metric("Species sampled", f"{len(progress):,}")

            unanswered = set(cal.loc[cal["answer"].isna(), "key"])
            later = [k for k in calibration_later() if k in unanswered]
            later_set = set(later)
            calib_mode = st.radio(
                "Work through", ["Newest first", "One species", "Come back to"], key="calib_mode",
                horizontal=True,
                format_func=lambda m: f"Come back to ({len(later)})" if m == "Come back to" else m,
                help="Newest first: every unanswered clip, last night's sample first, species mixed. "
                     "One species: work through a single species' clips. Come back to: clips you put aside; "
                     "they also wait at the end of the other two lists.",
            )
            if calib_mode == "Newest first":
                waiting = cal[cal["answer"].isna()].copy(deep=False)
                # Newest night first; within a night a stable shuffle, so species are mixed
                # but the order doesn't change between visits.
                waiting["_order"] = [random.Random(k).random() for k in waiting["key"]]
                waiting = waiting.sort_values(["Date", "_order"], ascending=[False, True])
                todo = [k for k in waiting["key"] if k not in later_set] + later
                newest = cal[cal["Date"] == cal["Date"].max()]
                n_new_done = int(newest["answer"].notna().sum())
                st.progress(n_new_done / len(newest),
                            text=f"{n_new_done} of {len(newest)} answered from last night's sample · "
                                 f"{len(todo):,} waiting in all")
                cal_species = cal.set_index("key").loc[todo[0], "Com_Name"] if todo else None
                sp_cal = cal[cal["Com_Name"] == cal_species].set_index("key")
                clip_heading = "**Next clip.**" if not todo or todo[0] not in later_set else \
                    "**A clip you put aside.**"
            elif calib_mode == "Come back to":
                todo = later
                cal_species = cal.set_index("key").loc[todo[0], "Com_Name"] if todo else None
                sp_cal = cal[cal["Com_Name"] == cal_species].set_index("key")
                clip_heading = f"**Put aside: 1 of {len(todo)}.**"
            else:
                cal_species = st.selectbox(
                    "Species", list(progress.index), key="calib_species",
                    # A status rather than live counts: Streamlit doesn't redraw the selected option's
                    # text when only its label changes, so a count lagged an answer behind the bar
                    # below. The status changes rarely, so it stays right.
                    format_func=lambda sp: f"{sp} · {calibration_status_label(sp, progress.loc[sp])}",
                    help="Species with the most clips are listed first. Each can hold up to "
                         f"{target} clips once the sample is complete. ✓ calibrated: accuracy measured; "
                         "⚠ unreliable: too often wrong to trust; in progress: fewer than "
                         f"{CALIB_MIN_ANSWERED} answers (or too few confidence bands) so far; all answered: "
                         "nothing left until more clips are sampled. The bar below shows how many you've answered.",
                )
                sp_cal = cal[cal["Com_Name"] == cal_species].set_index("key")
                order = sorted(sp_cal.index)
                random.Random(cal_species).shuffle(order)  # stable shuffle: same order on every visit
                todo = [k for k in order if pd.isna(sp_cal.loc[k, "answer"]) and k not in later_set] \
                    + [k for k in later if k in sp_cal.index]
                n_done = len(sp_cal) - len(todo)
                st.progress(n_done / len(sp_cal), text=f"{n_done} of {len(sp_cal)} clips answered for {cal_species}")
                clip_heading = f"**Clip {n_done + 1} of {len(sp_cal)}.**"

            if todo:
                key = todo[0]
                sci = sp_cal.loc[key, "Sci_Name"]
                with st.container(border=True):
                    st.markdown(f"{clip_heading} Is this a **{link_species_html(cal_species, new_tab=True)}**?",
                                unsafe_allow_html=True)
                    # Pickers in a narrow column to the right, so nothing sits empty above the garden clip.
                    g_col, r_col, pick_col = st.columns([2, 2, 1.1], gap="medium")
                    with pick_col:
                        cal_ref = choose_reference(sci, cal_species, key="calref", side=True)
                    with g_col:
                        st.caption("Your garden")
                        st.audio(clip_url(key), format="audio/mpeg")
                        try:
                            show_spectrogram(clip_spectrogram(key), key=f"spec_cal_{key}")
                        except Exception:
                            st.caption("Couldn't draw a spectrogram for this recording.")
                    with r_col:
                        show_reference(cal_ref, cal_species, key=f"cal_{key}", link=True)

                    # Similar species, collapsed so the main reference is heard first (limits
                    # priming). Chosen per species, never per clip, so they hint at nothing.
                    alts = comparison_species(cal_species, sci, cal)
                    with st.expander("Similar species to rule out", expanded=False):
                        if not alts:
                            st.caption(f"No relatives of the {link_species_html(cal_species, new_tab=True)} (same genus "
                                       "or family) have been recorded here yet. Species you say its clips really were "
                                       "will appear here too.", unsafe_allow_html=True)
                        else:
                            st.caption(f"The same for every {link_species_html(cal_species, new_tab=True)} clip: species "
                                       "you've said its clips really were, and relatives recorded at this site (same "
                                       "genus, then same family). Open only if unsure.", unsafe_allow_html=True)
                            alt_labels = [f"{a['com']} ({a['why']})" for a in alts]
                            a_l, a_r = st.columns(2, gap="medium")
                            with a_l:
                                alt_pick = st.segmented_control(
                                    "Compare with", alt_labels, default=alt_labels[0],
                                    key=f"calalt_{sci}") or alt_labels[0]
                                alt = alts[alt_labels.index(alt_pick)]
                                alt_ref = choose_reference(alt["sci"], alt["com"], key="calaltref")
                            with a_r:
                                show_reference(alt_ref, alt["com"], key=f"calalt_{key}", link=True)

                    instead_options = [""] + sorted(c for c in site_species() if c != cal_species) \
                        + NOT_A_LISTED_SPECIES
                    instead = st.selectbox(
                        "If it isn't, what was it? (optional)", instead_options, key=f"calib_instead_{key}",
                        format_func=lambda v: v or "Not sure, skip",
                        help="Only saved with a 'No' answer. It builds a record of which species get mistaken "
                             "for which and adds comparisons above; it doesn't change the accuracy figures.",
                    )
                    b_cols = st.columns(4)
                    for b_col, (answer, label) in zip(b_cols, CALIB_ANSWERS.items()):
                        b_col.button(label, key=f"calib_{answer}_{key}", width="stretch",
                                     on_click=save_calibration_answer,
                                     args=(key, answer, instead if answer == "no" else None))
                    b_cols[3].button(":material/schedule: Come back to this", key=f"calib_later_{key}",
                                     width="stretch", on_click=save_calibration_later, args=(key,),
                                     help="Not an answer: puts the clip aside without counting it. "
                                          "Find it under Work through → Come back to, or at the end of the list.")
            elif calib_mode == "Come back to":
                st.success("No clips put aside. Use Come back to this on any clip to save it for later.")
            elif cal_species is None:
                st.success("Every clip sampled so far is answered. New ones arrive each night after 03:45.")
            else:
                st.success(f"Every {cal_species} clip sampled so far is answered. More arrive each night "
                           f"until each confidence band has 25.")

            last = st.session_state.get("calib_last")
            last_key = last[1] if isinstance(last, tuple) else last
            if last_key and last_key in set(cal["key"]):
                st.button("↩️ Undo last answer", key="calib_undo", on_click=undo_last_calibration)

            # ── Results so far ──
            if cal_species is not None:
                answered = sp_cal[sp_cal["answer"].notna()]
                with st.expander(f"Results so far for {cal_species} ({len(answered)} answered)", expanded=False):
                    if answered.empty:
                        st.caption("Answer some clips to see results.")
                    else:
                        band_totals = species_band_counts(*db_signature, cal_species)
                        rows, weighted, weight_sum = [], 0.0, 0
                        for b, label in enumerate(cal_bands):
                            in_band = answered[answered["band"] == b]
                            yes = int((in_band["answer"] == "yes").sum())
                            n = len(in_band)
                            low, high = wilson_interval(yes, n)
                            rows.append({
                                "Confidence": label, "Answered": n, "Yes": yes,
                                "No": int((in_band["answer"] == "no").sum()),
                                "Can't tell": int((in_band["answer"] == "unsure").sum()),
                                "Correct": (yes / n) if n else None,
                                "95% range": f"{low:.0%}–{high:.0%}" if n else "",
                                "Detections in band": band_totals[b] if b < len(band_totals) else 0,
                            })
                            if n and b < len(band_totals):
                                weighted += band_totals[b] * yes / n
                                weight_sum += band_totals[b]
                        show_table(
                            pd.DataFrame(rows), hide_index=True, width="stretch",
                            column_config={"Correct": st.column_config.ProgressColumn(
                                "Correct", format="percent", min_value=0, max_value=1)},
                        )
                        if weight_sum:
                            st.metric("Estimated share of all its detections that are correct",
                                      f"{weighted / weight_sum:.0%}",
                                      help="Each band's result weighted by how many detections fall in that band, "
                                           "covering only bands with answers. The sample deliberately takes equal "
                                           "numbers per band, so an unweighted average would mislead.")
                        st.caption("'Can't tell' counts as not confirmed, as in Singer et al. (2024). "
                                   "Ranges are 95% Wilson intervals; they narrow as more clips are answered.")

    elif dq_view == "Accuracy":
        st.caption(
            "How often each species' detections are right at this site, measured from your blind answers "
            f"on Calibrate (method: Singer et al. 2024). A species needs {CALIB_MIN_ANSWERED} answers across "
            f"{CALIB_MIN_BANDS}+ confidence bands to be judged. Each gets the rule that keeps the most detections "
            f"while being at least {CALIB_TARGET:.0%} correct; with no such rule it's marked unreliable."
        )
        statuses = pd.Series({c: r["status"] for c, r in CALIB_RESULTS.items()}, dtype="object")
        a1, a2, a3 = st.columns(3)
        a1.metric("Calibrated", int((statuses == "calibrated").sum()))
        a2.metric("Unreliable", int((statuses == "unreliable").sum()),
                  help="Enough answers, but no rule reached 90% correct.")
        a3.metric("Still collecting answers", int((statuses == "pending").sum()))

        judged = {c: r for c, r in CALIB_RESULTS.items() if r["status"] != "pending"}
        if judged:
            def pct_range(ci):
                return f"{ci[0]:.0%}–{ci[1]:.0%}" if ci and not any(map(math.isnan, ci)) else ""
            table = pd.DataFrame([{
                "Species": c,
                "Status": "✓ Calibrated" if r["status"] == "calibrated" else "⚠ Unreliable",
                "Answered": r["answered"],
                "True positives": r["yes"],
                "False positives": r["no"],
                "Can't tell": r["unsure"],
                "Correct, all detections": r["precision_all"],
                "95% range (all)": pct_range(r.get("precision_all_ci")),
                "Rule": r.get("rule_text", "No rule reaches 90%"),
                "Correct with rule": r.get("precision"),
                "95% range (rule)": pct_range(r.get("precision_ci")),
                "Correct on unseen clips": r.get("cv_precision"),
                "Detections kept": r.get("retention"),
                "True detections kept": r.get("recall_sample"),
            } for c, r in sorted(judged.items(), key=lambda kv: (kv[1]["status"], kv[0]))])
            pct = lambda label, helptext: st.column_config.ProgressColumn(
                label, format="percent", min_value=0, max_value=1, help=helptext)
            show_table(
                table, hide_index=True, width="stretch",
                column_config={
                    "Correct, all detections": pct("Correct, all detections",
                                                   "Share of all its detections that are right, before any rule "
                                                   "(answers weighted by how many detections each band has)."),
                    "Correct with rule": pct("Correct with rule", "Share right among the detections the rule keeps."),
                    "Correct on unseen clips": pct("Correct on unseen clips",
                                                   "5-fold cross-validation: the rule chosen without a fifth of "
                                                   "the answers, tested on that fifth. A check against overfitting."),
                    "Detections kept": pct("Detections kept", "Share of all its detections that pass the rule."),
                    "True detections kept": pct("True detections kept",
                                                "Share of answered-correct clips the rule keeps: the cost of "
                                                "filtering in genuine birds."),
                    "False positives": st.column_config.NumberColumn("False positives", help="Answered 'No'."),
                    "Can't tell": st.column_config.NumberColumn(
                        "Can't tell", help="Counted as not confirmed. Many of these suggest a species is hard to "
                                           "verify by ear rather than misidentified."),
                },
            )
            st.caption("False negatives and true negatives (birds BirdNET missed) can't be measured, because "
                       "the recorder only keeps what it detected; this is the half of the confusion matrix "
                       "the data supports.")
        else:
            st.info(f"No species has {CALIB_MIN_ANSWERED} answers yet. Keep going on Calibrate; species "
                    "appear here as they reach the minimum.")

        pending = {c: r for c, r in CALIB_RESULTS.items() if r["status"] == "pending"}
        if pending:
            with st.expander(f"Progress towards the minimum ({len(pending)} species)"):
                show_table(pd.DataFrame([{
                    "Species": c, "Answered": r["answered"],
                    "Needed": max(CALIB_MIN_ANSWERED - r["answered"], 0),
                    "Bands covered": f"{r['bands']} of 6",
                } for c, r in sorted(pending.items(), key=lambda kv: -kv[1]["answered"])]),
                    hide_index=True, width="stretch")

        # ── What BirdNET mistakes for what ──
        st.subheader("Mistaken for")
        st.caption("When you answer 'No' on Calibrate you can say what it really was. This is the site's own "
                   "record of which species BirdNET confuses, built only from those optional notes. It isn't "
                   "used in the accuracy figures above.")
        mf_sample, _ = calibration_sample()
        mf_answers = calibration_answers()
        if not mf_sample.empty:
            mf = mf_sample.assign(instead=mf_sample["key"].map(lambda k: mf_answers.get(k, {}).get("instead")))
            mf = mf[mf["instead"].notna()]
        else:
            mf = mf_sample
        if mf.empty:
            st.info("No notes yet. Answer 'No' with 'If it isn't, what was it?' filled in to start the record.")
        else:
            show_table(
                mf.groupby(["Com_Name", "instead"]).size().reset_index(name="Clips")
                .sort_values("Clips", ascending=False)
                .rename(columns={"Com_Name": "BirdNET said", "instead": "You said it was"}),
                hide_index=True, width="stretch")

    elif dq_view == "Checks":

        # ── Recorder uptime ──
        st.subheader("Recorder uptime")
        st.caption(
            "Every day since recording began, shaded by how many detections were saved. Crosses mark days with "
            "no detections at all, and circles days with under a fifth of the usual for that fortnight: the "
            "recorder was probably off for some or all of the day. Bear these in mind when a chart dips, "
            "because a quiet day and a missing day look the same on a trend line."
        )
        up = recorder_days(*db_signature)
        if up.empty:
            st.info("No detections saved yet.")
        else:
            u1, u2, u3 = st.columns(3)
            u1.metric("Days since recording began", f"{len(up):,}")
            u2.metric("Days with no detections", f"{int((up['status'] == 'No detections').sum()):,}")
            u3.metric("Unusually low days", f"{int((up['status'] == 'Unusually low').sum()):,}",
                      help="Fewer than 20% of the median detections of the 15 days around it.")
            up = up.assign(week=up["date"] - pd.to_timedelta(up["date"].dt.day_of_week, unit="D"),
                           weekday=up["date"].dt.day_of_week)
            day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            grid = up.pivot(index="weekday", columns="week", values="n").reindex(range(7))
            labels = up.pivot(index="weekday", columns="week", values="date").reindex(range(7))
            fig = go.Figure(go.Heatmap(
                x=grid.columns, y=day_names, z=np.log10(grid.where(grid > 0) + 1).to_numpy(),
                customdata=np.dstack([labels.apply(lambda c: c.dt.strftime("%a %d %b %Y")).to_numpy(),
                                      grid.fillna(0).astype(int).to_numpy()]),
                colorscale=[[0, "#e4ece0"], [1, "#2e5435"]], showscale=False, xgap=2, ygap=2,
                hovertemplate="%{customdata[0]}<br>%{customdata[1]:,} detections<extra></extra>",
            ))
            for status, symbol in (("No detections", "x-thin-open"), ("Unusually low", "circle-open")):
                flagged = up[up["status"] == status]
                if len(flagged):
                    fig.add_trace(go.Scatter(
                        x=flagged["week"], y=[day_names[d] for d in flagged["weekday"]], mode="markers",
                        name=status, marker=dict(symbol=symbol, size=9, color="#b4552f", line=dict(width=2)),
                        customdata=np.stack([flagged["date"].dt.strftime("%a %d %b %Y"), flagged["n"]], axis=-1),
                        hovertemplate="%{customdata[0]}<br>%{customdata[1]} detections · " + status.lower()
                                      + "<extra></extra>",
                    ))
            fig.update_layout(height=250, yaxis=dict(autorange="reversed", title=""),
                              xaxis=dict(title="", tickformat="%b", dtick="M1"),
                              legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None),
                              margin=dict(t=40))
            st.plotly_chart(style_fig(fig), width="stretch", key="uptime_calendar")
            gaps = up[up["status"] != "Recording"]
            if len(gaps):
                with st.expander(f"Days to check ({len(gaps)})"):
                    show_table(gaps.assign(Date=gaps["date"].dt.strftime("%a %d %b %Y"))[
                                     ["Date", "n", "status"]].rename(columns={"n": "Detections", "status": "Status"}),
                                 hide_index=True, width="stretch")
        st.divider()

        # ── One-off detections ──
        st.subheader("One-off detections")
        st.caption(
            "Species detected only once on a given day. A bird within range almost always calls more "
            "than once (at this site, birds that are certainly present had a lone detection on only "
            "3% of days), so these are mostly misidentifications. "
            + ("Species not yet calibrated have these hidden; choose 'Everything BirdNET recorded' "
               "under Filter birds to include them." if hide_one_offs
               else "They're currently included in the dashboard.")
        )
        oo = one_off_detections(*db_signature, start_date, end_date)
        o1, o2, o3 = st.columns(3)
        o1.metric("One-off detections", f"{len(oo):,}", help="In the period chosen in the sidebar.")
        o2.metric("Species involved", f"{oo['Com_Name'].nunique():,}")
        o3.metric("Species seen only as one-offs",
                  f"{len(set(oo['Com_Name']) - set(filtered['Com_Name'])) if hide_one_offs else '—'}",
                  help="Species in this period whose every day had just one detection, so the filter hides them completely.")
        if len(oo):
            show_table(
                oo[["Date", "Time", "Com_Name", "Confidence"]].rename(columns={"Com_Name": "Species"}),
                hide_index=True, width="stretch", height=min(38 * len(oo) + 40, 300),
                column_config={"Confidence": st.column_config.NumberColumn(format="%.2f")},
            )
            if available_clip_keys():
                prefix = clips_prefix(r2_settings())
                oo = oo.assign(key=prefix + "/" + oo["Date"].astype(str) + "/" + oo["File_Name"].map(safe_clip_name))
                playable = oo[oo["key"].isin(available_clip_keys())]
                if len(playable):
                    labels = [f"{r.Com_Name} · {pd.to_datetime(r.Date):%d %b} {str(r.Time)[:5]} · {r.Confidence:.0%}"
                              for r in playable.itertuples()]
                    pick = st.selectbox(f"Listen to a one-off ({len(playable):,} with recordings)", labels,
                                        key="oneoff_listen")
                    row = playable.iloc[labels.index(pick)]
                    l_col, r_col, pick_col = st.columns([2, 2, 1.1], gap="medium")
                    with pick_col:
                        oneoff_ref = choose_reference(row["Sci_Name"], row["Com_Name"], key="oneoffref", side=True)
                    with l_col:
                        st.caption("Your garden")
                        st.audio(clip_url(row["key"]), format="audio/mpeg")
                        try:
                            show_spectrogram(clip_spectrogram(row["key"]), key=f"spec_oneoff_{row['key']}")
                        except Exception:
                            st.caption("Couldn't draw a spectrogram for this recording.")
                    with r_col:
                        show_reference(oneoff_ref, row["Com_Name"], key=f"oneoff_{row['key']}", link=True)
        st.divider()

        # ── Confidence Distribution ──
        st.subheader("Confidence Distribution")

        cd_topn = st.slider("Top N species", 5, 30, 20, key="cd_topn")
        cd_box = st.checkbox("Overlay box plot", value=True, key="cd_box")

        cd_df = filtered.dropna(subset=["Confidence"]).copy(deep=False)

        if len(cd_df) == 0:
            st.info("No confidence data available.")
        else:
            # Sort species by median confidence
            medians = cd_df.groupby("Com_Name")["Confidence"].median().sort_values()
            top_cd = medians.tail(cd_topn).index.tolist()
            cd_df = cd_df[cd_df["Com_Name"].isin(top_cd)].copy(deep=False)
            # Reorder by median
            species_order = medians.loc[medians.index.isin(top_cd)].index.tolist()

            color_map = {
                sp: NATURE_PALETTE[i % len(NATURE_PALETTE)]
                for i, sp in enumerate(species_order)
            }

            fig = px.violin(
                cd_df, x="Confidence", y="Com_Name",
                orientation="h",
                title="Confidence Distribution by Species",
                labels={"Confidence": "Confidence", "Com_Name": "Species"},
                color="Com_Name",
                color_discrete_map=color_map,
                category_orders={"Com_Name": species_order},
            )
            if cd_box:
                fig.update_traces(box_visible=True)
            fig.update_layout(showlegend=False, height=max(400, len(species_order) * 28))
            st.plotly_chart(style_fig(fig), width="stretch")

        st.divider()

        # ── Species not on the British List ──
        st.subheader("Species not on the British List")
        st.caption("Species BirdNET named that aren't in the UK status table, which covers every species on the "
                   "British List (BOU). They are almost always misidentifications of birds that don't occur here. "
                   "Their detections still count everywhere, shown as 'Review Recording'; the Calibrate tab is the "
                   "way to check them.")
        if len(review_df):
            todo = (review_df.dropna(subset=["timestamp"]).groupby(["Com_Name", "Sci_Name"])
                    .agg(Detections=("timestamp", "size"), First=("timestamp", "min"), Last=("timestamp", "max"))
                    .sort_values("Detections", ascending=False).reset_index())
            todo["First"] = todo["First"].dt.strftime("%d %b %Y")
            todo["Last"] = todo["Last"].dt.strftime("%d %b %Y")
            show_table(todo.rename(columns={"Com_Name": "Species", "Sci_Name": "Latin name",
                                              "First": "First heard", "Last": "Last heard"}),
                         hide_index=True, width="stretch")
        else:
            st.success("Every species recorded in this period is on the British List.")

    elif dq_view == "Methods":
        try:
            methods_text = METHODS_PATH.read_text(encoding="utf-8")
        except OSError:
            st.warning("The methods write-up (methods.md) is missing.")
        else:
            # Figures that are settings in the code are filled in, so the text can't drift from them.
            st.markdown(methods_text.format(
                target_pct=f"{CALIB_TARGET:.0%}", min_answered=CALIB_MIN_ANSWERED,
                min_bands=CALIB_MIN_BANDS, min_support=CALIB_MIN_SUPPORT,
            ))


# ── Species ─────────────────────────────────────────────────────────────────
elif page in ("Species", "Community"):
    sp_all = filtered.dropna(subset=["timestamp"]).copy(deep=False)
    if sp_all.empty:
        st.info("No species available for the current filters.")
    else:
        sp_all["date"] = sp_all["timestamp"].dt.date

        def longest_streak(dates):
            """Longest run of consecutive days in a collection of dates."""
            days = sorted(set(dates))
            best = run = 1
            for prev, cur in zip(days, days[1:]):
                run = run + 1 if (cur - prev).days == 1 else 1
                best = max(best, run)
            return best if days else 0

        species_pairs = (
            sp_all[["Com_Name", "Sci_Name"]].drop_duplicates().sort_values("Com_Name").reset_index(drop=True)
        )
        species_labels = (species_pairs["Com_Name"] + "  (" + species_pairs["Sci_Name"] + ")").tolist()
        bird_of_day = species_labels[
            int(hashlib.md5(str(datetime.date.today()).encode()).hexdigest(), 16) % len(species_labels)
        ]
        _open = st.session_state.pop("_open_species", None)
        if _open:
            _match = [lbl for lbl, com in zip(species_labels, species_pairs["Com_Name"]) if com == _open]
            if _match:
                st.session_state["se_species"] = _match[0]
            else:
                st.info(f"{_open} wasn't recorded in the period and filters chosen, so its profile can't be shown.")
        if st.session_state.get("se_species") not in species_labels:
            st.session_state["se_species"] = bird_of_day

        if page == "Species":
            sp_view = page_tabs("species", {
                "All species": (":material/list:", "Every species recorded; click one to open it"),
                "One species": (":material/flutter_dash:", "Profile, facts and when it's about"),
                "UK survey map": (":material/map:", "Where each species is counted across the UK, 1994–2024"),
            })
        else:
            sp_view = page_tabs("community", {
                "Seasonal calendar": (":material/calendar_month:", "When each species is about, and when migrants come and go"),
                "Make-up & diversity": (":material/donut_small:", "Which kinds of bird make up the garden, and how varied it is"),
                "How species relate": (":material/hub:", "Which birds behave alike and turn up together"),
                "Conservation": (":material/shield:", "Red and Amber listed birds, and the groups the UK tracks"),
            })

        if sp_view == "One species":
            chosen_label = st.selectbox("Choose a species", species_labels, key="se_species")
            row = species_pairs.iloc[species_labels.index(chosen_label)]
            se_com, se_sci = row["Com_Name"], row["Sci_Name"]
            sp_df = sp_all[sp_all["Com_Name"] == se_com]
            if chosen_label == bird_of_day:
                st.caption("⭐ Bird of the day: a different species is picked each day.")

            se_status = sp_df["UK_Status"].mode().iloc[0] if len(sp_df) else "Unknown"
            se_diet = sp_df["Diet"].mode().iloc[0] if len(sp_df) else "Unclassified"
            se_cons = sp_df["Conservation"].mode().iloc[0] if len(sp_df) else "Not assessed"
            cons_text = {"Red": "Red-listed", "Amber": "Amber-listed", "Green": "Green-listed"}.get(se_cons, se_cons)
            cons_fg = text_on(CONSERVATION_COLORS.get(se_cons, "#c4c3ba"))
            badges = (
                f'<span title="{html.escape(CONSERVATION_DEFINITIONS.get(se_cons, ""))} '
                f'(UK Birds of Conservation Concern 5, 2021)" '
                f'style="background:{CONSERVATION_COLORS.get(se_cons, "#c4c3ba")};color:{cons_fg} !important;padding:3px 10px;'
                f'border-radius:8px;font-size:0.85rem;font-weight:600;margin-right:8px">{html.escape(cons_text)}</span>' +
                f'<span style="background:{UK_STATUS_COLORS.get(se_status, "#a3a196")};'
                f'color:{text_on(UK_STATUS_COLORS.get(se_status, "#a3a196"))} !important;padding:3px 10px;'
                f'border-radius:8px;font-size:0.85rem;font-weight:600;margin-right:8px">{html.escape(str(se_status))}</span>'
                f'<span style="background:{DIET_COLORS.get(se_diet, "#8c9c8c")};'
                f'color:{text_on(DIET_COLORS.get(se_diet, "#8c9c8c"))} !important;padding:3px 10px;'
                f'border-radius:8px;font-size:0.85rem;font-weight:600;margin-right:8px">{html.escape(str(se_diet))}</span>'
                + accuracy_badge(se_com, CALIB_RESULTS)
            )

            wiki = fetch_wiki_summary(se_sci) or fetch_wiki_summary(se_com)
            img_col, text_col = st.columns([1, 2], gap="large")
            with img_col:
                if wiki and wiki["thumbnail_url"]:
                    st.image(wiki["thumbnail_url"], width="stretch")
            with text_col:
                st.markdown(f"### {se_com}")
                st.markdown(f"*{se_sci}*")
                st.markdown(badges, unsafe_allow_html=True)
                if wiki:
                    st.markdown(wiki["extract"])
                    if wiki["page_url"]:
                        st.markdown(f"[Read more on Wikipedia]({wiki['page_url']})")
                else:
                    st.caption("Couldn't load a description from Wikipedia.")

            st.divider()
            days_seen = sp_df["date"].nunique()
            f1, f2, f3, f4, f5 = st.columns(5)
            f1.metric("Detections", f"{len(sp_df):,}")
            f2.metric("Days recorded", f"{days_seen:,}")
            first_ts, last_ts = sp_df["timestamp"].min(), sp_df["timestamp"].max()
            f3.metric("First seen", f"{first_ts.day} {first_ts:%b}", help=f"{first_ts:%A %d %B %Y, %H:%M}")
            f4.metric("Last seen", f"{last_ts.day} {last_ts:%b}", help=f"{last_ts:%A %d %B %Y, %H:%M}")
            _streak = longest_streak(sp_df['date'])
            f5.metric("Longest streak", f"{_streak} day{'s' if _streak != 1 else ''}",
                      help="Most consecutive days it was recorded.")

            # ── Garden recording beside the reference, as on the Calibrate tab ──
            st.subheader(f"How the {se_com} sounds")
            se_clips = find_clips(se_com) if available_clip_keys() else pd.DataFrame()
            clip_key = None
            # Both pickers sit in a row above the pair, so the players and spectrograms line up.
            pick_col, ref_pick_col = st.columns(2, gap="medium")
            with ref_pick_col:
                se_ref = choose_reference(se_sci, se_com, key="seref")
            if not se_clips.empty:
                choices = pick_clips(se_clips, best=5, latest=5).reset_index(drop=True)
                labels = [f"{r.why} · {pd.to_datetime(r.Date):%a %d %b %Y} {str(r.Time)[:5]} · "
                          f"{r.Confidence:.0%} confident" for r in choices.itertuples()]
                with pick_col:
                    chosen_clip = st.selectbox(
                        "Garden recording", labels, key=f"se_clip_{se_com}",
                        help=f"{len(se_clips):,} recording{'s' if len(se_clips) != 1 else ''} of the "
                             f"{se_com} stored; choose from the most confident and the most recent.",
                    )
                clip_key = choices.loc[labels.index(chosen_clip), "key"]
            g_col, r_col = st.columns(2, gap="medium")
            with g_col:
                st.caption("Your garden")
                if clip_key is None:
                    st.caption(f"No recordings of the {se_com} are stored yet.")
                else:
                    st.audio(clip_url(clip_key), format="audio/mpeg")
                    try:
                        show_spectrogram(clip_spectrogram(clip_key), key=f"spec_se_{clip_key}")
                    except Exception:
                        st.caption("Couldn't draw a spectrogram for this recording.")
            with r_col:
                show_reference(se_ref, se_com, key=f"se_{se_sci}")

            st.subheader(f"When the {se_com} is about")
            c_day, c_season = st.columns(2, gap="large")
            with c_day:
                by_hour = sp_df.groupby("hour").size().reindex(range(24), fill_value=0) / max(days_seen, 1)
                fig = px.bar(x=by_hour.index, y=by_hour.values,
                             labels={"x": "Hour of day", "y": "Detections per day recorded"},
                             title="Through the day")
                fig.update_traces(marker_color=PRIMARY, marker_line_width=0,
                                  hovertemplate="%{x}:00 — %{y:.1f}<extra></extra>")
                fig.update_layout(xaxis=dict(dtick=3, range=[-0.5, 23.5]), height=300, bargap=0.1)
                st.plotly_chart(style_fig(fig), width="stretch")
            with c_season:
                weekly = (
                    sp_df.assign(week_start=sp_df["timestamp"].dt.to_period("W").dt.start_time)
                    .groupby("week_start").size()
                )
                all_weeks = pd.date_range(sp_all["timestamp"].min().to_period("W").start_time,
                                          sp_all["timestamp"].max().to_period("W").start_time, freq="7D")
                weekly = weekly.reindex(all_weeks, fill_value=0)
                fig = px.bar(x=weekly.index, y=weekly.values,
                             labels={"x": "", "y": "Detections per week"}, title="Through the season")
                fig.update_traces(marker_color=TERTIARY, marker_line_width=0,
                                  hovertemplate="Week of %{x|%d %b %Y} — %{y}<extra></extra>")
                fig.update_layout(height=300, bargap=0.1)
                st.plotly_chart(style_fig(fig), width="stretch")

            # ── Seasonality: UK-wide (GBIF) beside this garden ──
            st.markdown("**Through the year**")
            uk_vals, uk_total = uk_seasonality(se_sci)
            st.caption("Across the UK (GBIF records)")
            if uk_vals is not None:
                st.markdown(seasonality_strip(
                    uk_vals, [f"{v:.0%} of its peak month, relative to all UK bird records" for v in uk_vals]),
                    unsafe_allow_html=True)
            elif uk_total is not None:
                st.caption(f"Too few UK records on GBIF to show a pattern ({uk_total:,} since 2005).")
            else:
                st.caption("Couldn't reach GBIF just now.")
            # Garden: detections per recording day in each month, so months with less
            # recording don't look quieter. Months with no recording are hatched.
            rec_days = sp_all.groupby(sp_all["timestamp"].dt.month)["date"].nunique()
            sp_by_month = sp_df.groupby(sp_df["timestamp"].dt.month).size()
            garden_rate = {m: sp_by_month.get(m, 0) / rec_days[m] for m in rec_days.index}
            g_peak = max(garden_rate.values(), default=0) or 1
            g_vals = [garden_rate[m] / g_peak if m in garden_rate else None for m in range(1, 13)]
            g_notes = [f"{garden_rate[m]:.1f} detections per day recorded" if m in garden_rate
                       else "no recordings in this month" for m in range(1, 13)]
            st.caption("In your garden")
            st.markdown(seasonality_strip(g_vals, g_notes), unsafe_allow_html=True)
            st.caption("Darker means a bigger share of the year's activity. UK strip: each month's share of all "
                       f"UK bird records on GBIF ({GBIF_YEARS.replace(',', '–')}) that are this species, which "
                       "evens out the seasons when more people go birding. Garden strip: detections per day "
                       "recorded, in the selected period. Hatched months have no recordings.")

            st.subheader(f"Where the {se_com} is found")
            bbs_code = bbs_trends().get("species", {}).get(se_sci, {}).get("code")
            has_survey_map = bbs_code is not None and bbs_map_file(bbs_code).exists()
            map_view = "Records (GBIF)"
            if has_survey_map:
                map_view = st.segmented_control(
                    "Map", ["Records (GBIF)", "Survey counts by year (BBS)"], default="Records (GBIF)",
                    key=f"se_map_{se_sci}", label_visibility="collapsed") or "Records (GBIF)"
            if map_view == "Records (GBIF)":
                taxon_key = gbif_taxon_key(se_sci)
                if taxon_key:
                    gbif_distribution_map(taxon_key)
                    st.caption(f"Density of UK records on [GBIF](https://www.gbif.org/species/{int(taxon_key)}), "
                               "all years. Shows where people have recorded it, so busy birding areas look denser.")
                else:
                    st.caption("Couldn't find this species on GBIF just now.")
            else:
                bbs_survey_map(bbs_code, se_com)
                st.caption(BBS_MAP_CAPTION)

            bbs_trend_section(se_sci, se_com)

        elif sp_view == "UK survey map":
            # Every species with a Breeding Bird Survey map, garden species under BirdNET's names.
            garden = {sci: com for com, sci in site_species().items()}
            by_code = {}  # one entry per survey species: some have two Latin names (e.g. Jackdaw)
            for sci, v in sorted(bbs_trends().get("species", {}).items(), key=lambda kv: kv[0] not in garden):
                if v.get("code") and v["code"] not in by_code and bbs_map_file(v["code"]).exists():
                    by_code[v["code"]] = sci
            entries = {sci: bbs_trends()["species"][sci] for sci in by_code.values()}
            if not entries:
                st.info("The survey maps aren't available just now.")
            else:
                names = {sci: garden.get(sci, v["bbs_name"]) for sci, v in entries.items()}
                order = sorted(entries, key=lambda s: names[s].lower())
                counts = species_detection_counts(*database_cache_signature(DB_PATH))
                if st.session_state.get("ukmap_species") not in order:
                    heard = [s for s in order if s in garden]
                    st.session_state["ukmap_species"] = (max(heard, key=lambda s: counts.get(garden[s], 0))
                                                         if heard else order[0])
                um_sci = st.selectbox(
                    "Species", order, key="ukmap_species",
                    format_func=lambda s: names[s] + ("  · heard in your garden" if s in garden else ""),
                    help="Species counted by the Breeding Bird Survey that are in this dashboard's lists. "
                         "Sensitive species (e.g. Red Kite, Barn Owl) aren't in the survey's published counts.")
                um_com = names[um_sci]
                if um_sci in garden:
                    st.markdown(f"Open the {link_species_html(um_com)} profile for what your garden hears.",
                                unsafe_allow_html=True)
                bbs_survey_map(entries[um_sci]["code"], um_com, height=600)
                st.caption(BBS_MAP_CAPTION)
                bbs_trend_section(um_sci, um_com)

        elif sp_view == "All species":
            summary = (
                sp_all.groupby(["Com_Name", "Sci_Name"])
                .agg(
                    Status=("UK_Status", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                    Diet=("Diet", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                    Conservation=("Conservation", lambda x: x.mode().iloc[0] if len(x.mode()) else ""),
                    Detections=("Com_Name", "size"),
                    Days=("date", "nunique"),
                    First=("timestamp", "min"),
                    Last=("timestamp", "max"),
                    Confidence=("Confidence", "mean"),
                )
                .reset_index()
            )
            summary["Streak"] = summary["Com_Name"].map(
                sp_all.groupby("Com_Name")["date"].apply(longest_streak)
            )
            def accuracy_label(com):
                r = CALIB_RESULTS.get(com)
                if not r or r["status"] == "pending":
                    return ""
                return "⚠ unreliable" if r["status"] == "unreliable" else f"✓ {r['precision']:.0%} correct"
            summary["Accuracy"] = summary["Com_Name"].map(accuracy_label)
            summary["Habitat"] = habitat_of(summary["Sci_Name"]).values
            summary = summary.sort_values("Detections", ascending=False).reset_index(drop=True)

            # Bird of the day: a banner linking to its profile, so it isn't buried on the other tab.
            bod_row = species_pairs.iloc[species_labels.index(bird_of_day)]
            bod_com, bod_sci = bod_row["Com_Name"], bod_row["Sci_Name"]
            bod_stats = summary[summary["Com_Name"] == bod_com].iloc[0]
            bod_wiki = fetch_wiki_summary(bod_sci) or fetch_wiki_summary(bod_com)

            def open_bird_of_day():
                st.session_state["se_species"] = bird_of_day
                st.session_state["pagetabs_species"] = "One species"

            with st.container(border=True, key="bird_of_day_banner"):
                pic_col, info_col = st.columns([1, 4], vertical_alignment="center")
                if bod_wiki and bod_wiki["thumbnail_url"]:
                    pic_col.image(bod_wiki["thumbnail_url"], width=170)
                else:
                    pic_col.markdown(":material/flutter_dash:")
                cons = str(bod_stats["Conservation"])
                cons_colour = CONSERVATION_COLORS.get(cons, "#c4c3ba")
                cons_text = {"Red": "Red-listed", "Amber": "Amber-listed", "Green": "Green-listed"}.get(cons, cons)
                first_sentence = ""
                if bod_wiki and bod_wiki.get("extract"):
                    first_sentence = re.split(r"(?<=[.!?])\s+", bod_wiki["extract"].strip())[0]
                last_seen = pd.Timestamp(bod_stats["Last"])
                info_col.markdown(
                    f'<div style="font-size:0.75rem;font-weight:700;letter-spacing:0.08em;'
                    f'text-transform:uppercase;color:#D2603A !important">Bird of the day</div>'
                    f'<div style="font-size:1.35rem;font-weight:700;line-height:1.25">{html.escape(bod_com)} '
                    f'<span style="font-size:0.95rem;font-weight:400;font-style:italic;color:#5E6B6A !important">'
                    f'{html.escape(bod_sci)}</span> '
                    f'<span style="background:{cons_colour};color:{text_on(cons_colour)} !important;padding:2px 9px;'
                    f'border-radius:8px;font-size:0.75rem;font-weight:600;vertical-align:middle">'
                    f'{html.escape(cons_text)}</span></div>'
                    f'<div style="color:#5E6B6A !important;font-size:0.9rem;margin-top:2px">'
                    f'{int(bod_stats["Detections"]):,} detection{"s" if int(bod_stats["Detections"]) != 1 else ""} on '
                    f'{int(bod_stats["Days"]):,} day{"s" if int(bod_stats["Days"]) != 1 else ""} · '
                    f'last heard {last_seen.day} {last_seen:%b %Y}</div>'
                    + (f'<div style="font-size:0.9rem;margin-top:6px">{html.escape(first_sentence)}</div>'
                       if first_sentence else ""),
                    unsafe_allow_html=True,
                )
                info_col.button("Open its profile", icon=":material/arrow_forward:", key="open_bird_of_day",
                                on_click=open_bird_of_day, type="primary")

            # Filters: each narrows the list; leaving one empty means "all".
            filter_specs = [
                ("Conservation", "Conservation", CONSERVATION_ORDER),
                ("Status", "UK status", UK_STATUS_ORDER),
                ("Diet", "Diet", list(DIET_COLORS)),
                ("Habitat", "Habitat", HABITAT_ORDER),
            ]
            shown = summary
            for (col, label, order), slot in zip(filter_specs, st.columns(len(filter_specs))):
                present = set(summary[col].astype(str))
                options = [o for o in order if o in present] + sorted(present - set(order))
                picked = slot.multiselect(label, options, key=f"allsp_filter_{col}", placeholder="All")
                if picked:
                    shown = shown[shown[col].astype(str).isin(picked)]
            shown = shown.reset_index(drop=True)

            a1, a2, a3 = st.columns(3)
            a1.metric("Species shown" if len(shown) < len(summary) else "Species recorded",
                      f"{len(shown):,}" + (f" of {len(summary):,}" if len(shown) < len(summary) else ""))
            a2.metric("Seen on one day only", f"{int((shown['Days'] == 1).sum()):,}")
            rec_start = sp_all["timestamp"].min()
            a3.metric("Recording since", f"{rec_start.day} {rec_start:%b %Y}")

            if shown.empty:
                st.info("No species match those filters.")
            else:
                st.caption("Click a species to open its profile, or a column heading to sort "
                           "(e.g. Detections, to find the rarest).")

                table = shown[["Com_Name", "Conservation", "Status", "Diet", "Habitat", "Detections", "Days",
                               "First", "Last", "Streak", "Confidence", "Accuracy"]].rename(
                    columns={"Com_Name": "Species", "Status": "UK status"})
                palettes = {"Conservation": CONSERVATION_COLORS, "UK status": UK_STATUS_COLORS,
                            "Diet": DIET_COLORS, "Habitat": HABITAT_COLORS}

                def tint(value, palette):
                    colour = palette.get(str(value))
                    if not colour:
                        return ""
                    return f"background-color: rgba({_hex_to_rgb(colour)}, 0.2); color: #1E2A2B"

                styled = table.style
                for col, palette in palettes.items():
                    styled = styled.map(tint, palette=palette, subset=[col])
                styled = styled.map(lambda v: "color: #b23c2f" if str(v).startswith("⚠") else "",
                                    subset=["Accuracy"])

                show_table(
                    styled,
                    hide_index=True,
                    width="stretch",
                    height=min(38 * len(table) + 40, 560),
                    key="all_species_table",
                    column_config={
                        "Species": st.column_config.TextColumn("Species", pinned=True),
                        "Conservation": st.column_config.TextColumn(
                            "Conservation", help="UK Birds of Conservation Concern 5 (2021)"),
                        "Diet": st.column_config.TextColumn("Diet", help="Main diet (AVONET)"),
                        "Habitat": st.column_config.TextColumn("Habitat", help=HABITAT_HELP),
                        "Detections": st.column_config.ProgressColumn(
                            "Detections", format="%d", min_value=0, max_value=int(summary["Detections"].max())),
                        "Days": st.column_config.NumberColumn("Days recorded", format="%d"),
                        "First": st.column_config.DateColumn("First seen", format="D MMM YYYY"),
                        "Last": st.column_config.DateColumn("Last seen", format="D MMM YYYY"),
                        "Streak": st.column_config.NumberColumn(
                            "Longest streak", format="%d days", help="Most consecutive days recorded"),
                        "Confidence": st.column_config.NumberColumn(
                            "Avg confidence", format="%.2f", help="Average BirdNET confidence"),
                        "Accuracy": st.column_config.TextColumn(
                            "Accuracy", help="From blind calibration (Data Quality → Calibrate); blank until "
                                             f"a species has {CALIB_MIN_ANSWERED} answers."),
                    },
                )

        elif sp_view == "Seasonal calendar":
            st.subheader("Month by month")
            st.caption("When each species is about through the year. Darker means more activity that month.")
            ph1, ph2 = st.columns(2)
            pheno_top_n = ph1.slider("Number of species", 5, 60, 25, key="pheno_top_n")
            pheno_metric = ph2.radio("Measure", ["Days recorded", "Detections"], horizontal=True,
                                     key="pheno_metric")
            if pheno_metric == "Detections":
                pheno_agg = sp_all.groupby(["Com_Name", "month"]).size()
            else:
                pheno_agg = sp_all.groupby(["Com_Name", "month"])["date"].nunique()
            pheno_species = pheno_agg.groupby("Com_Name").sum().nlargest(pheno_top_n).index.tolist()
            months_present = sorted(sp_all["month"].unique())
            pivot = (
                pheno_agg.unstack(fill_value=0)
                .reindex(index=pheno_species, columns=months_present, fill_value=0)
            )
            fig = px.imshow(
                pivot.values, x=[MONTH_LABELS[m] for m in months_present], y=pheno_species,
                color_continuous_scale=HEATMAP_SCALE, aspect="auto",
                labels={"x": "", "y": "", "color": pheno_metric},
            )
            fig.update_traces(hovertemplate="%{y}, %{x}: %{z}<extra></extra>")
            fig.update_layout(height=max(360, len(pheno_species) * 22 + 60), coloraxis_showscale=False,
                              xaxis=dict(side="top"))
            st.plotly_chart(style_fig(fig), width="stretch")

            st.divider()

            # ── Migration timeline ──
            st.subheader("Migration timeline")
            st.caption(
                "When each migrant was heard: a tick for every day it was recorded, on a line from first to last. "
                "Sorted by arrival. ◀ means it was already here at the start of the period shown, and ▶ that it was still being heard at the end, "
                "so the true arrival or departure is outside the record. Uses the Filter birds settings, so stray "
                "misidentifications don't stretch the dates."
            )
            mig_groups = {"Summer visitor": "Summer visitors", "Winter visitor": "Winter visitors",
                          "Passage migrant": "Passage migrants"}
            mig_status = st.radio("Show", list(mig_groups), format_func=mig_groups.get, horizontal=True,
                                  key="mig_status", label_visibility="collapsed")
            mig = sp_all[sp_all["UK_Status"] == mig_status].assign(date=lambda d: d["timestamp"].dt.normalize())
            if mig.empty:
                st.info(f"No {mig_groups[mig_status].lower()} recorded for the current filters.")
            else:
                # Winter visitors straddle the new year, so their seasons run July to June.
                if mig_status == "Winter visitor":
                    mig["season"] = np.where(mig["date"].dt.month >= 7, mig["date"].dt.year, mig["date"].dt.year - 1)
                    season_name = lambda y: f"winter {y}/{(y + 1) % 100:02d}"
                else:
                    mig["season"] = mig["date"].dt.year
                    season_name = lambda y: str(y)
                seasons = sorted(mig["season"].unique())
                season = seasons[-1]
                if len(seasons) > 1:
                    season = st.selectbox("Season", seasons, index=len(seasons) - 1, format_func=season_name,
                                          key=f"mig_season_{mig_status}")
                sea = mig[mig["season"] == season]
                rec_start = sp_all["timestamp"].min().normalize()
                rec_end = sp_all["timestamp"].max().normalize()
                per_sp = (sea.groupby("Com_Name")["date"].agg(first="min", last="max", days="nunique")
                          .sort_values("first", ascending=False))
                per_sp["before"] = per_sp["first"] <= rec_start + pd.Timedelta(days=2)
                per_sp["after"] = per_sp["last"] >= rec_end - pd.Timedelta(days=2)
                fig = go.Figure()
                for sp, r in per_sp.iterrows():
                    fig.add_trace(go.Scatter(x=[r["first"], r["last"]], y=[sp, sp], mode="lines",
                                             line=dict(color="#d9d8d0", width=6), hoverinfo="skip", showlegend=False))
                ticks = sea.drop_duplicates(["Com_Name", "date"])
                fig.add_trace(go.Scatter(
                    x=ticks["date"], y=ticks["Com_Name"], mode="markers", showlegend=False,
                    marker=dict(symbol="line-ns-open", size=11, color=PRIMARY, line=dict(width=2, color=PRIMARY)),
                    hovertemplate="%{y}<br>heard %{x|%a %d %b %Y}<extra></extra>",
                ))
                for flag, col, sym, text in (("before", "first", "◀", "already here at the start of the period shown"),
                                             ("after", "last", "▶", "still being heard")):
                    f = per_sp[per_sp[flag]]
                    if len(f):
                        fig.add_trace(go.Scatter(
                            x=f[col], y=f.index, mode="text", text=[sym] * len(f), showlegend=False,
                            textposition="middle left" if flag == "before" else "middle right",
                            textfont=dict(color="#6b6a63", size=12),
                            hovertemplate="%{y}: " + text + "<extra></extra>",
                        ))
                fig.update_layout(height=max(220, 26 * len(per_sp) + 80),
                                  yaxis=dict(title="", categoryorder="array", categoryarray=list(per_sp.index)),
                                  xaxis=dict(title="", tickformat="%b", dtick="M1"))
                st.plotly_chart(style_fig(fig), width="stretch", key="migration_timeline")
                with st.expander(f"Dates for {len(per_sp)} {mig_groups[mig_status].lower()}"):
                    tbl = per_sp.iloc[::-1].reset_index().rename(columns={"Com_Name": "Species"})
                    tbl["First heard"] = tbl["first"].dt.strftime("%d %b %Y") + np.where(tbl["before"], " (or earlier)", "")
                    tbl["Last heard"] = tbl["last"].dt.strftime("%d %b %Y") + np.where(tbl["after"], " (still here)", "")
                    show_table(tbl[["Species", "First heard", "Last heard", "days"]].rename(
                        columns={"days": "Days heard"}), hide_index=True, width="stretch")

        elif sp_view == "Make-up & diversity":
            mk_df = sp_all.copy(deep=False)
            mk_df["year"] = mk_df["timestamp"].dt.year.astype(int)
            mk_c1, mk_c2 = st.columns([1, 1])
            mk_res = mk_c1.radio("Group by", ["Week", "Month"], horizontal=True, key="community_res")
            compare_years = False
            if mk_df["year"].nunique() >= 2:
                compare_years = mk_c2.toggle("Compare years", value=False, key="community_compare_years",
                                             help="Overlay each year's diversity on the same January–December axis.")
            mk_df["period"] = mk_df["timestamp"].dt.to_period("W" if mk_res == "Week" else "M").dt.start_time
            mk_df["season_pos"] = mk_df["week"] if mk_res == "Week" else mk_df["month"]
            season_axis = (
                dict(title="Week of year", dtick=4)
                if mk_res == "Week"
                else dict(title="Month", tickmode="array",
                          tickvals=list(MONTH_LABELS.keys()), ticktext=list(MONTH_LABELS.values()))
            )
            unit = mk_res.lower()

            # ── Community make-up ──
            st.subheader("Community make-up")
            st.caption(f"How many different species from each group were recorded each {unit}.")
            comp_mode = st.radio(
                "Group species by", ["UK Status", "Diet", "Conservation", "Habitat"], horizontal=True,
                key="comp_over_time",
                help="Conservation: the UK Birds of Conservation Concern lists (BoCC5, 2021). Red = highest "
                     "concern. Diet: AVONET trophic niche (Tobias et al. 2022). Habitat: " + HABITAT_HELP)
            comp_col = {"UK Status": "UK_Status", "Diet": "Diet", "Conservation": "Conservation",
                        "Habitat": "Habitat"}[comp_mode]
            comp_src = mk_df[["period", "Com_Name", "Sci_Name"] + ([comp_col] if comp_col != "Habitat" else [])]
            if comp_col == "Habitat":
                comp_src = comp_src.assign(Habitat=habitat_of(comp_src["Sci_Name"]))
            comp = comp_src.groupby(["period", comp_col])["Com_Name"].nunique().reset_index(name="Species")
            if comp_col == "Conservation":
                group_order = [c for c in CONSERVATION_ORDER if c in set(comp[comp_col])]
            elif comp_col == "Habitat":
                group_order = [c for c in HABITAT_ORDER if c in set(comp[comp_col])]
            elif comp_col == "UK_Status":
                group_order = attribute_colours("UK status", comp[comp_col])[1]
            else:
                group_order = comp.groupby(comp_col)["Species"].sum().sort_values(ascending=False).index.tolist()
            cmap = {"UK_Status": status_color_map(comp[comp_col].unique()), "Diet": DIET_COLORS,
                    "Conservation": CONSERVATION_COLORS, "Habitat": HABITAT_COLORS}[comp_col]
            fig = px.bar(comp, x="period", y="Species", color=comp_col, color_discrete_map=cmap,
                         category_orders={comp_col: group_order},
                         labels={"period": "", "Species": f"Species per {unit}", comp_col: comp_mode})
            fig.update_traces(marker_line_width=0)
            fig.update_layout(height=360, barmode="stack", bargap=0.1)
            st.plotly_chart(style_fig(fig), width="stretch")
            if comp_col == "Conservation":
                conservation_key()
            elif comp_col == "Habitat":
                st.caption(HABITAT_HELP)

            st.divider()

            # ── Diversity ──
            st.subheader("Diversity")
            div_index = st.radio(
                "Index", ["Shannon", "Simpson"], horizontal=True, key="div_index",
                help=(
                    "Both indices rise when there are more species and when detections are spread "
                    "evenly between them, rather than dominated by a few. Shannon is more sensitive "
                    "to rare species; Simpson to the commonest ones."
                ),
            )
            st.caption(
                "Higher means a richer, more even mix of species. A drop can mean fewer species, "
                "or one or two species dominating the recordings."
            )

            def diversity(counts):
                p = counts / counts.sum()
                return float(-(p * np.log(p)).sum()) if div_index == "Shannon" else float(1 - (p ** 2).sum())

            group_cols = ["year", "season_pos"] if compare_years else ["period"]
            div = (
                mk_df.groupby(group_cols)["Com_Name"]
                .apply(lambda s: diversity(s.value_counts().to_numpy(dtype=float)))
                .reset_index(name="Index")
            )
            y_title = "Shannon index (H′)" if div_index == "Shannon" else "Simpson index (1 − D)"
            if compare_years:
                div["Year"] = div["year"].astype(str)
                fig = px.line(div, x="season_pos", y="Index", color="Year", markers=True,
                              labels={"Index": y_title}, color_discrete_sequence=NATURE_PALETTE)
                fig.update_layout(xaxis=season_axis)
            else:
                fig = px.line(div, x="period", y="Index", markers=True, labels={"period": "", "Index": y_title})
                fig.update_traces(line=dict(color=SECONDARY, width=2), marker=dict(size=5, color=SECONDARY))
            fig.update_layout(height=320)
            st.plotly_chart(style_fig(fig), width="stretch")

        elif sp_view == "How species relate":
            st.subheader("Which birds have similar habits")
            st.caption(
                "Each dot is a species. Species close together share a similar pattern of activity, "
                "by time of day, month or season (choose below). Shaded areas group species that "
                "peak at the same time. Hover over a dot to see which bird it is."
            )

            nmds_c1, nmds_c2, nmds_c3 = st.columns(3)
            with nmds_c1:
                nmds_matrix = st.selectbox(
                    "Compare species by",
                    ["Species × Peak Activity Time", "Species × Month", "Species × Season"],
                    format_func=lambda v: {"Species × Peak Activity Time": "Time of day",
                                           "Species × Month": "Month",
                                           "Species × Season": "Season"}[v],
                    key="nmds_matrix",
                )
            with nmds_c2:
                # Same options and colours as every other species chart.
                if st.session_state.get("nmds_colour") not in SPECIES_COLOUR_OPTIONS:
                    st.session_state["nmds_colour"] = SPECIES_COLOUR_OPTIONS[0]
                nmds_colour = st.selectbox(
                    "Colour dots by", SPECIES_COLOUR_OPTIONS, key="nmds_colour",
                    help="Colour each species by its conservation list (BoCC5), UK status, diet (AVONET) "
                         "or UK breeding habitat. The outlines group species by when they peak.",
                )
            with nmds_c3:
                nmds_min_det = st.slider(
                    "Only species with at least this many detections", 1, 100, 5, key="nmds_min_det",
                    help="Species with very few detections land in unreliable positions.",
                )

            # Filter to species with enough detections
            nmds_det_counts = filtered["Com_Name"].value_counts()
            nmds_valid_species = nmds_det_counts[nmds_det_counts >= nmds_min_det].index.tolist()
            nmds_df = filtered[filtered["Com_Name"].isin(nmds_valid_species)].copy(deep=False)

            if len(nmds_valid_species) < 5:
                st.warning(
                    f"Only {len(nmds_valid_species)} species meet the minimum detection threshold. "
                    "At least 5 are needed for this chart. Try lowering the threshold or broadening filters."
                )
            else:
                nmds_ts = nmds_df.dropna(subset=["timestamp"]).copy(deep=False)

                # Build pivot table based on chosen matrix
                _season_map = {1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
                               6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn",
                               11: "Autumn", 12: "Winter"}
                if nmds_matrix == "Species × Peak Activity Time":
                    nmds_ts["_unit"] = nmds_ts["hour"].apply(assign_time_bucket)
                    all_cols = list(TIME_BUCKET_COLORS.keys())
                elif nmds_matrix == "Species × Month":
                    nmds_ts["_unit"] = nmds_ts["month"].map(MONTH_LABELS)
                    all_cols = list(MONTH_LABELS.values())
                else:  # Species × Season
                    nmds_ts["_unit"] = nmds_ts["month"].map(_season_map)
                    all_cols = list(SEASON_COLORS.keys())

                nmds_pivot = nmds_ts.pivot_table(
                    index="Com_Name", columns="_unit", values="timestamp",
                    aggfunc="count", fill_value=0,
                )
                # Ensure all columns present
                for c in all_cols:
                    if c not in nmds_pivot.columns:
                        nmds_pivot[c] = 0
                nmds_pivot = nmds_pivot[all_cols]

                # Normalise rows to proportions
                row_sums = nmds_pivot.sum(axis=1).replace(0, 1)
                nmds_norm = nmds_pivot.div(row_sums, axis=0)

                species_list = nmds_norm.index.tolist()
                coords, stress = compute_nmds(nmds_norm.values, tuple(species_list))

                # Build result DataFrame with metadata
                nmds_result = pd.DataFrame({
                    "Species": species_list,
                    "NMDS1": coords[:, 0],
                    "NMDS2": coords[:, 1],
                })

                # Add metadata per species
                sp_meta = nmds_df.groupby("Com_Name").agg(
                    Diet=("Diet", lambda x: x.mode().iloc[0] if len(x.mode()) else "Unclassified"),
                    UK_Status=("UK_Status", lambda x: x.mode().iloc[0] if len(x.mode()) else "Unknown"),
                    Detections=("Com_Name", "count"),
                ).reset_index().rename(columns={"Com_Name": "Species"})

                # Dominant time bucket
                nmds_ts["_tb"] = nmds_ts["hour"].apply(assign_time_bucket)
                tb_counts = nmds_ts.groupby(["Com_Name", "_tb"]).size().reset_index(name="n")
                dom_tb = tb_counts.loc[tb_counts.groupby("Com_Name")["n"].idxmax()][["Com_Name", "_tb"]]
                dom_tb.columns = ["Species", "Dominant_Time_Bucket"]

                # Peak season
                nmds_ts["_season"] = nmds_ts["month"].map(_season_map)
                season_counts = nmds_ts.groupby(["Com_Name", "_season"]).size().reset_index(name="n")
                peak_season = season_counts.loc[season_counts.groupby("Com_Name")["n"].idxmax()][["Com_Name", "_season"]]
                peak_season.columns = ["Species", "Peak_Season"]

                nmds_result = nmds_result.merge(sp_meta, on="Species", how="left")
                nmds_result = nmds_result.merge(dom_tb, on="Species", how="left")
                nmds_result = nmds_result.merge(peak_season, on="Species", how="left")

                # Dot colours: the shared species attributes and colours used across the dashboard.
                n_attrs = species_attributes(nmds_result["Species"])
                for col in ("UK status", "Conservation", "Habitat"):
                    nmds_result[col] = nmds_result["Species"].astype(str).map(n_attrs[col])
                nmds_result["Diet"] = nmds_result["Species"].astype(str).map(n_attrs["Diet"])
                color_map, color_order = attribute_colours(nmds_colour, nmds_result[nmds_colour])
                nmds_result = nmds_result.rename(columns={"Dominant_Time_Bucket": "Peak time",
                                                          "Peak_Season": "Peak season"})

                fig_nmds = px.scatter(
                    nmds_result,
                    x="NMDS1", y="NMDS2",
                    color=nmds_colour,
                    color_discrete_map=color_map,
                    category_orders={nmds_colour: color_order},
                    hover_name="Species",
                    hover_data={
                        "Conservation": True, "UK status": True, "Diet": True, "Habitat": True,
                        "Peak time": True, "Peak season": True, "Detections": True,
                        "NMDS1": False, "NMDS2": False,
                    },
                )
                fig_nmds.update_traces(marker=dict(size=11, line=dict(width=1, color="rgba(30,42,43,0.35)")))
                # The axes have no units; only distances between dots matter.
                fig_nmds.update_xaxes(showticklabels=False, title="")
                fig_nmds.update_yaxes(showticklabels=False, title="")
                fig_nmds.update_layout(height=520)

                # Draw convex hulls grouped by the dominant feature-matrix category
                # (i.e. which column of the matrix each species peaks in)
                from scipy.spatial import ConvexHull

                # Determine each species' dominant matrix column
                _dominant = nmds_pivot.idxmax(axis=1)  # Series: Com_Name -> column label
                _dominant.name = "_dominant_matrix_cat"
                nmds_result = nmds_result.merge(
                    _dominant.reset_index().rename(columns={"Com_Name": "Species"}),
                    on="Species", how="left",
                )

                # Outlines group species by when they peak. They're neutral and labelled in place, so
                # any number of groups (12 months) stays readable and they never compete with the
                # dot colours.
                _hull_title = {"Species × Peak Activity Time": "Peak time", "Species × Season": "Peak season",
                               "Species × Month": "Peak month"}.get(nmds_matrix, "Group")
                for group_name, grp in nmds_result.groupby("_dominant_matrix_cat"):
                    if len(grp) < 3:
                        continue
                    pts = grp[["NMDS1", "NMDS2"]].values
                    try:
                        hull = ConvexHull(pts)
                    except Exception:
                        continue
                    hull_idx = list(hull.vertices) + [hull.vertices[0]]
                    fig_nmds.add_trace(go.Scatter(
                        x=pts[hull_idx, 0], y=pts[hull_idx, 1],
                        mode="lines", fill="toself",
                        fillcolor="rgba(94,107,106,0.05)",
                        line=dict(color="rgba(94,107,106,0.55)", width=1.2, dash="dot"),
                        name=f"{_hull_title}: {group_name}", showlegend=False,
                        hoveron="fills", hoverinfo="name",
                    ))
                    # Label the group on its outline: at the top-most vertex, just above it.
                    top = pts[hull.vertices][pts[hull.vertices][:, 1].argmax()]
                    fig_nmds.add_annotation(
                        x=top[0], y=top[1], text=str(group_name), showarrow=False, yshift=12,
                        font=dict(size=12, color="#1E2A2B"), bgcolor="rgba(255,253,248,0.85)",
                        borderpad=2,
                    )

                fig_nmds.update_layout(legend=dict(title=nmds_colour))
                st.plotly_chart(style_fig(fig_nmds), width="stretch")
                st.caption(f"Dot colour: {nmds_colour if nmds_colour == 'UK status' else nmds_colour.lower()}. Dotted outlines group species by their "
                           f"{_hull_title.lower()} (labelled on each outline); hover inside one to see it.")
                if nmds_colour == "Conservation":
                    conservation_key()

                if stress < 0.05:
                    quality = "excellent"
                elif stress < 0.1:
                    quality = "good"
                elif stress < 0.2:
                    quality = "fair"
                else:
                    quality = "poor: treat the layout as a rough guide"
                with st.expander("About this chart"):
                    st.markdown(
                        f"This is an **NMDS ordination** (non-metric multidimensional scaling) of "
                        f"{len(species_list)} species. Each species' detections are turned into a profile "
                        "(for example, its share of detections in each part of the day), and the chart "
                        "places species so that similar profiles sit close together.\n\n"
                        f"**How well the 2D layout fits:** stress {stress:.3f}, which is {quality}. "
                        "Below 0.05 is excellent, below 0.1 good, below 0.2 fair."
                    )

            st.divider()

            # ── Species Co-occurrence ──
            st.subheader("Which birds turn up together")
            st.caption(
                "How often two species are recorded in the same hour (or day). Darker squares mean the pair "
                "usually turn up together; 1.0 means the rarer of the two was never recorded without the other."
            )
            co1, co2 = st.columns(2)
            co_topn = co1.slider("Number of species", 5, 25, 15, key="co_topn",
                                 help="The most frequently recorded species are included.")
            co_unit = co2.radio("Together means in the same", ["Hour", "Day"], horizontal=True, key="co_unit",
                                help="Common garden birds are recorded almost every day, so 'Hour' shows more contrast.")

            co_df = filtered.dropna(subset=["timestamp"]).copy(deep=False)

            if len(co_df) == 0:
                st.info("No data available for co-occurrence analysis.")
            else:
                top_co = co_df["Com_Name"].value_counts().head(co_topn).index.tolist()
                co_df = co_df[co_df["Com_Name"].isin(top_co)].copy(deep=False)

                if co_unit == "Day":
                    co_df["unit"] = co_df["timestamp"].dt.date.astype(str)
                else:
                    co_df["unit"] = co_df["timestamp"].dt.strftime("%Y-%m-%d-%H")

                presence = co_df.groupby(["unit", "Com_Name"]).size().unstack(fill_value=0)
                presence = (presence > 0).astype(int)
                # Ensure all top species are columns
                for sp in top_co:
                    if sp not in presence.columns:
                        presence[sp] = 0
                presence = presence[top_co]

                dot = presence.T.values @ presence.values  # species x species
                counts = presence.sum(axis=0).values
                min_counts = np.minimum(counts[:, None], counts[None, :])
                min_counts[min_counts == 0] = 1  # avoid division by zero
                norm_co = dot / min_counts
                np.fill_diagonal(norm_co, 0)

                fig = px.imshow(
                    norm_co,
                    x=top_co, y=top_co,
                    color_continuous_scale=HEATMAP_SCALE,
                    labels={"color": "Together"},
                    aspect="auto",
                )
                fig.update_traces(hovertemplate="%{y} + %{x}: %{z:.2f}<extra></extra>")
                fig.update_layout(
                    coloraxis_colorbar=dict(
                        title="Together",
                        tickfont=dict(size=11, color="#4a5c44"),
                        title_font=dict(size=12, color="#4a5c44"),
                        thickness=14,
                    ),
                )
                fig.update_layout(height=max(420, co_topn * 28 + 120))
                st.plotly_chart(style_fig(fig), width="stretch")

        elif sp_view == "Conservation":
            st.caption("Uses the UK Birds of Conservation Concern lists (BoCC5, 2021) and the period chosen "
                       "in the sidebar; 'All time' gives the fullest picture. For the habitat groups behind "
                       "the UK's farmland, woodland and wetland bird indicators, see Community → "
                       "Make-up & diversity, grouped by Habitat.")
            cons_df = sp_all[["timestamp", "date", "Com_Name", "Sci_Name", "Conservation"]]
            heard = cons_df.drop_duplicates("Com_Name")
            n_red = int((heard["Conservation"] == "Red").sum())
            n_amber = int((heard["Conservation"] == "Amber").sum())
            c1, c2, c3 = st.columns(3)
            c1.metric("Red-listed species heard", f"{n_red:,}")
            c2.metric("Amber-listed species heard", f"{n_amber:,}")
            c3.metric("Of conservation concern", f"{(n_red + n_amber) / max(len(heard), 1):.0%}",
                      help="Share of the species heard in this period that are Red or Amber listed.")

            # ── Share of concern over time ──
            st.subheader("Share of species of conservation concern")
            st.caption("Each week, the share of species heard that are Red or Amber listed. It shows when the "
                       "garden matters most: e.g. spring for summer migrants, winter for visiting thrushes.")
            wk = cons_df.assign(week=cons_df["timestamp"].dt.to_period("W-SUN").dt.start_time)
            per_week = (wk.drop_duplicates(["week", "Com_Name"]).groupby("week")["Conservation"]
                        .value_counts().unstack(fill_value=0))
            # Partial weeks (start/end of the record) have fewer species, which skews the share.
            full_weeks = wk.groupby("week")["date"].nunique()
            per_week = per_week[full_weeks.reindex(per_week.index).fillna(0) >= 4]
            if len(per_week) < 2:
                st.info("Choose a longer period in the sidebar to see this change over time.")
            else:
                total = per_week.sum(axis=1)
                fig = go.Figure()
                for cat in ("Red", "Amber"):
                    share = per_week.get(cat, pd.Series(0, index=per_week.index)) / total * 100
                    counts = per_week.get(cat, pd.Series(0, index=per_week.index))
                    fig.add_trace(go.Scatter(
                        x=per_week.index, y=share, name=f"{cat}-listed", mode="lines", stackgroup="one",
                        line=dict(color=CONSERVATION_COLORS[cat], width=2),
                        customdata=np.stack([counts, total], axis=-1),
                        hovertemplate=f"Week of %{{x|%d %b}}: %{{customdata[0]}} of %{{customdata[1]}} species "
                                      f"{cat}-listed (%{{y:.0f}}%)<extra></extra>"))
                fig.update_layout(height=320, yaxis=dict(title="% of species heard that week", range=[0, 100]),
                                  xaxis=dict(title=""), legend=dict(orientation="h", y=1.08, x=0, traceorder="normal"))
                st.plotly_chart(style_fig(fig), width="stretch", key="cons_share")
            conservation_key()

            # ── Red-list watch ──
            st.divider()
            st.subheader("Red-list watch")
            watch_list = st.radio("List", ["Red", "Amber"], horizontal=True, key="cons_watch_list",
                                  format_func=lambda c: f"{c}-listed")
            latest_year = int(cons_df["timestamp"].dt.year.max())
            wdf = cons_df[(cons_df["Conservation"] == watch_list) & (cons_df["timestamp"].dt.year == latest_year)]
            st.caption(f"Every day each {watch_list}-listed species was heard in {latest_year}: one tick per day, "
                       "most often heard at the top. A ready-made record for your county bird recorder.")
            if wdf.empty:
                st.info(f"No {watch_list}-listed species heard in {latest_year} for the current filters.")
            else:
                days = wdf.assign(day=wdf["timestamp"].dt.normalize()).drop_duplicates(["Com_Name", "day"])
                per_sp = (days.groupby("Com_Name")["day"].agg(first="min", last="max", days="nunique")
                          .sort_values("days"))
                rec_start = cons_df["timestamp"].min().normalize()
                fig = go.Figure(go.Scatter(
                    x=days["day"], y=days["Com_Name"], mode="markers", showlegend=False,
                    marker=dict(symbol="line-ns-open", size=11, color=CONSERVATION_COLORS[watch_list],
                                line=dict(width=2, color=CONSERVATION_COLORS[watch_list])),
                    hovertemplate="%{y}<br>heard %{x|%a %d %b %Y}<extra></extra>"))
                fig.update_layout(height=max(220, 24 * len(per_sp) + 80),
                                  yaxis=dict(title="", categoryorder="array", categoryarray=list(per_sp.index)),
                                  xaxis=dict(title="", tickformat="%b", dtick="M1"))
                st.plotly_chart(style_fig(fig), width="stretch", key=f"cons_watch_{watch_list}")
                with st.expander(f"Dates for {len(per_sp)} {watch_list}-listed species"):
                    tbl = per_sp.iloc[::-1].reset_index().rename(columns={"Com_Name": "Species"})
                    tbl["First heard"] = tbl["first"].dt.strftime("%d %b %Y") + np.where(
                        tbl["first"] <= rec_start + pd.Timedelta(days=2), " (or earlier)", "")
                    tbl["Last heard"] = tbl["last"].dt.strftime("%d %b %Y")
                    show_table(tbl[["Species", "First heard", "Last heard", "days"]].rename(
                        columns={"days": "Days heard"}), hide_index=True, width="stretch")

            # ── Aerial insect-eaters ──
            st.divider()
            st.subheader("Aerial insect-eaters")
            aerial = [sp for sp in aerial_insectivores() if sp in set(cons_df["Com_Name"].astype(str))]
            st.caption("Birds that catch insects on the wing (AVONET: aerial lifestyle, invertivore diet), a "
                       "group in steep national decline. When they were here, and how warmth, wind and rain "
                       "change their activity compared with similar days in the same month.")
            if not aerial:
                st.info("No aerial insect-eaters heard in this period.")
            else:
                adf = cons_df[cons_df["Com_Name"].astype(str).isin(aerial)]
                adays = adf.assign(day=adf["timestamp"].dt.normalize()).drop_duplicates(["Com_Name", "day"])
                fig = go.Figure()
                for i, sp in enumerate(aerial):
                    sd = adays[adays["Com_Name"].astype(str) == sp]
                    fig.add_trace(go.Scatter(
                        x=sd["day"], y=[sp] * len(sd), mode="markers", name=sp, showlegend=False,
                        marker=dict(symbol="line-ns-open", size=11, color=PRIMARY, line=dict(width=2, color=PRIMARY)),
                        hovertemplate=f"{sp}<br>heard %{{x|%a %d %b %Y}}<extra></extra>"))
                fig.update_layout(height=max(180, 34 * len(aerial) + 80),
                                  xaxis=dict(title="", tickformat="%b", dtick="M1"), yaxis=dict(title=""))
                st.plotly_chart(style_fig(fig), width="stretch", key="cons_aerial_timeline")

                lat_lon = sp_all[["Lat", "Lon"]].dropna()
                if lat_lon.empty:
                    st.caption("Weather comparison needs the recorder's location.")
                else:
                    _, a_weather = fetch_weather(
                        float(lat_lon["Lat"].mode().iloc[0]), float(lat_lon["Lon"].mode().iloc[0]),
                        sp_all["timestamp"].min().strftime("%Y-%m-%d"), sp_all["timestamp"].max().strftime("%Y-%m-%d"))
                    if a_weather is None:
                        st.caption("Couldn't fetch weather data from Open-Meteo just now.")
                    else:
                        day_counts = sp_all.groupby(["date", "Com_Name"]).size().reset_index(name="n")
                        wx_cols = a_weather[["date", "temp_max", "precip_sum", "wind_max"]]
                        rows = []
                        for label, col in (("Warmest third of days", "temp_max"),
                                           ("Windiest third of days", "wind_max"),
                                           ("Rainy days (1 mm+)", "precip_sum")):
                            eff = species_weather_effects(day_counts, wx_cols, col, 1.0)
                            if eff.empty:
                                continue
                            for r in eff[eff["Species"].isin(aerial + ["All birds"])].itertuples():
                                rows.append({"Species": r.Species, "Weather": label,
                                             "Change": f"{ratio_label(r.ratio)} ({ratio_label(r.lo)} to {ratio_label(r.hi)})",
                                             "Evidence": r.evidence})
                        if rows:
                            tbl = pd.DataFrame(rows).pivot(index="Species", columns="Weather", values="Change")
                            ev = pd.DataFrame(rows).pivot(index="Species", columns="Weather", values="Evidence")
                            tbl = tbl.where(ev.ne("No clear difference"), tbl + " ·")
                            show_table(tbl.reset_index(), hide_index=True, width="stretch")
                            st.caption("Activity compared with the opposite third of days (or dry days) in the same "
                                       "month, with 95% ranges. Entries marked · show no clear difference. Compare "
                                       "with 'All birds': wind and rain also make every bird harder to hear. Method: "
                                       "Data Quality → Methods, section 7.")
                        else:
                            st.caption("Not enough days yet to compare their activity with the weather.")

# ── Nearby Sightings ─────────────────────────────────────────────────────
elif page == "Nearby Sightings":
    st.subheader("Nearby Sightings")
    st.caption("Recent bird observations from iNaturalist near your recording station.")

    # Extract station location
    if not station_has_location(*db_signature):
        st.warning("No location data available for your station.")
    else:
        stn_lat = 52.2387
        stn_lon = 0.2477

        col_r, col_d, col_reset = st.columns([1, 1, 0.5])
        with col_r:
            radius_km = st.slider("Radius (km)", 5, 50, 25)
        with col_d:
            days_back = st.slider("Days back", 7, 90, 30)
        with col_reset:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Reset map"):
                st.session_state["inat_map_key"] = st.session_state.get("inat_map_key", 0) + 1

        map_key = st.session_state.get("inat_map_key", 0)

        data = fetch_inat_nearby(stn_lat, stn_lon, radius_km, days_back)

        if data is None:
            st.warning("Could not reach iNaturalist. Please try again later.")
        else:
            results = data.get("results", [])
            rows = []
            for obs in results:
                taxon = obs.get("taxon") or {}
                loc = obs.get("location", "")
                if not loc or not taxon.get("name"):
                    continue
                olat, olng = loc.split(",")
                rows.append({
                    "species": taxon.get("preferred_common_name", taxon.get("name", "")),
                    "sci_name": taxon.get("name", ""),
                    "lat": float(olat),
                    "lon": float(olng),
                    "observed_on": obs.get("observed_on", ""),
                    "place_guess": obs.get("place_guess", ""),
                    "uri": obs.get("uri", ""),
                })

            if not rows:
                st.info("No recent bird observations found nearby.")
            else:
                inat_df = pd.DataFrame(rows)

                # Cross-reference with garden detections
                garden_sci = set(species_catalog["Sci_Name"].dropna().unique())
                inat_df["Seen in garden"] = inat_df["sci_name"].isin(garden_sci)

                import pydeck as pdk  # only needed for this map

                event = st.pydeck_chart(pdk.Deck(
                    map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
                    initial_view_state=pdk.ViewState(
                        latitude=stn_lat, longitude=stn_lon, zoom=10, pitch=0,
                    ),
                    layers=[
                        pdk.Layer(
                            "ScatterplotLayer",
                            id="observations",
                            data=inat_df,
                            get_position=["lon", "lat"],
                            get_radius=350,
                            get_fill_color=[234, 85, 50, 210],
                            get_line_color=[255, 255, 255, 220],
                            line_width_min_pixels=1,
                            stroked=True,
                            pickable=True,
                            auto_highlight=True,
                            highlight_color=[255, 200, 0, 200],
                        ),
                        pdk.Layer(
                            "ScatterplotLayer",
                            id="station",
                            data=pd.DataFrame([{"lat": stn_lat, "lon": stn_lon, "species": "Your station"}]),
                            get_position=["lon", "lat"],
                            get_radius=500,
                            get_fill_color=[30, 100, 220, 230],
                            get_line_color=[255, 255, 255, 255],
                            line_width_min_pixels=2,
                            stroked=True,
                            pickable=True,
                        ),
                    ],
                    tooltip={
                        "html": "<div style='padding:6px 10px'>"
                                "<b style='font-size:15px'>{species}</b><br/>"
                                "<i style='color:#555'>{sci_name}</i><br/>"
                                "<span style='color:#333'>📅 {observed_on}</span><br/>"
                                "<span style='color:#333'>📍 {place_guess}</span>"
                                "</div>",
                        "style": {"backgroundColor": "white",
                                  "color": "#222", "fontSize": "14px",
                                  "borderRadius": "8px",
                                  "boxShadow": "0 2px 8px rgba(0,0,0,0.15)"},
                    },
                ), on_select="rerun", selection_mode="multi-object", key=f"inat_map_{map_key}", height=600)

                st.divider()

                # Filter table to selection if points clicked on map
                selected_indices = []
                if event and event.selection and event.selection.get("indices"):
                    # indices is dict keyed by layer id
                    selected_indices = event.selection["indices"].get("observations", [])

                if selected_indices:
                    table_df = inat_df.iloc[selected_indices]
                    st.caption(f"Showing {len(selected_indices)} selected observation(s). Click empty area on map to reset.")
                else:
                    table_df = inat_df

                total_obs = len(table_df)
                unique_species = table_df["sci_name"].nunique()
                garden_overlap = table_df.loc[table_df["Seen in garden"], "sci_name"].nunique()
                most_reported = table_df["species"].value_counts().idxmax()

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Observations", total_obs)
                m2.metric("Unique species", unique_species)
                m3.metric("Also in your garden", garden_overlap)
                m4.metric("Most reported", most_reported)

                display_df = table_df[["species", "sci_name", "observed_on", "place_guess", "Seen in garden", "uri"]].copy(deep=False)
                display_df.columns = ["Species", "Scientific name", "Date", "Location", "Seen in garden", "iNat link"]
                display_df = display_df.sort_values("Date", ascending=False).reset_index(drop=True)

                show_table(
                    display_df,
                    column_config={
                        "iNat link": st.column_config.LinkColumn("iNat link", display_text="View"),
                    },
                    width="stretch",
                )

# ── Birthday Easter Egg ──────────────────────────────────────────────────────
elif page == "\U0001f382":
    if "bday_balloons_shown" not in st.session_state:
        st.session_state["bday_balloons_shown"] = True
        st.balloons()

    st.markdown(
        '<div class="birthday-banner">&#x2727; H A P P Y &nbsp; B I R T H D A Y &#x2727;</div>',
        unsafe_allow_html=True,
    )

    # Filter to Feb 23 across all years
    bday_all = filtered[
        (filtered["timestamp"].dt.month == 2) & (filtered["timestamp"].dt.day == 23)
    ]

    if bday_all.empty:
        st.info("No birds recorded on your birthday yet — check back tonight!")
    else:
        # Year selector
        bday_years = sorted(bday_all["timestamp"].dt.year.unique())
        bday_year_opts = ["All years"] + [str(y) for y in bday_years]
        bday_year_sel = st.selectbox("Year", bday_year_opts, index=0, key="bday_year")

        if bday_year_sel == "All years":
            bday = bday_all.copy(deep=False)
            bday_year_label = "All Years"
        else:
            bday = bday_all[bday_all["timestamp"].dt.year == int(bday_year_sel)].copy(deep=False)
            bday_year_label = bday_year_sel

        # KPI metrics
        k1, k2, k3 = st.columns(3)
        k1.metric("Total Detections", f"{len(bday):,}")
        k2.metric("Unique Species", f"{bday['Com_Name'].nunique():,}")
        k3.metric("Years of Data", f"{bday['timestamp'].dt.year.nunique()}")

        st.divider()

        # Birthday Birds — horizontal bar chart
        st.subheader("Birthday Birds")
        bday_sp = (
            bday["Com_Name"].value_counts()
            .reset_index()
        )
        bday_sp.columns = ["Species", "Count"]
        bday_sp = bday_sp.sort_values("Count", ascending=True)

        fig_sp = px.bar(
            bday_sp, x="Count", y="Species", orientation="h",
            title=f"Species Detected on Feb 23 · {bday_year_label}",
            color="Count",
            color_continuous_scale=[[0, NATURE_PALETTE[6]], [1, NATURE_PALETTE[0]]],
            labels={"Count": "Detections", "Species": ""},
        )
        fig_sp.update_coloraxes(showscale=False)
        fig_sp.update_traces(marker_line_width=0)
        st.plotly_chart(style_fig(fig_sp), width="stretch")

        st.divider()

        # Hourly activity chart (same style as Community page)
        st.subheader("Hourly Activity on Feb 23")
        bday_show_species = st.checkbox("Show by species", value=False, key="bday_by_species")

        if bday_show_species:
            bday_top = bday["Com_Name"].value_counts().head(20).index.tolist()
            bday_tod = bday[bday["Com_Name"].isin(bday_top)].copy(deep=False)
            bday_sp_hour = bday_tod.groupby(["hour", "Com_Name"]).size().reset_index(name="Count")
            bday_sp_cmap = {
                sp: NATURE_PALETTE[i % len(NATURE_PALETTE)]
                for i, sp in enumerate(bday_top)
            }
            fig_hr = px.area(
                bday_sp_hour, x="hour", y="Count",
                color="Com_Name",
                title=f"Activity by Hour · Feb 23 · {bday_year_label}",
                labels={"hour": "Hour of day", "Count": "Detections", "Com_Name": "Species"},
                category_orders={"Com_Name": bday_top},
                color_discrete_map=bday_sp_cmap,
            )
            fig_hr.update_layout(xaxis=dict(dtick=1))
            fig_hr.update_traces(marker_line_width=0)
            bday_hourly_total = bday.groupby("hour").size().reset_index(name="Count")
            fig_hr.add_scatter(
                x=bday_hourly_total["hour"], y=bday_hourly_total["Count"],
                mode="lines+markers",
                line=dict(color="#1a2416", width=2.5, dash="dot"),
                marker=dict(size=5, color="#1a2416"),
                name="Total", showlegend=True,
            )
        else:
            bday_hourly = bday.groupby("hour").size().reset_index(name="Count")
            fig_hr = px.area(
                bday_hourly, x="hour", y="Count",
                title=f"Activity by Hour · Feb 23 · {bday_year_label}",
                labels={"hour": "Hour of day", "Count": "Detections"},
            )
            fig_hr.update_traces(
                line=dict(color=PRIMARY, width=2),
                fillcolor="rgba(61,107,68,0.14)",
                marker=dict(size=5, color=PRIMARY),
                mode="lines+markers",
            )
            fig_hr.update_layout(xaxis=dict(dtick=1))
        st.plotly_chart(style_fig(fig_hr), width="stretch")

        st.divider()

        # Fun birthday stats
        st.subheader("Fun Birthday Stats")
        f1, f2, f3 = st.columns(3)

        earliest_row = bday.loc[bday["timestamp"].dt.time.idxmin()]
        earliest_time = earliest_row["timestamp"].strftime("%H:%M")
        f1.metric("Earliest Bird", earliest_row["Com_Name"], delta=earliest_time, delta_color="off")

        most_common = bday["Com_Name"].value_counts().idxmax()
        most_common_n = bday["Com_Name"].value_counts().max()
        f2.metric("Most Common Birthday Bird", most_common, delta=f"{most_common_n} detections", delta_color="off")

        rarest = bday["Com_Name"].value_counts()
        rarest_sp = rarest[rarest == rarest.min()]
        rarest_label = rarest_sp.index[0] if len(rarest_sp) == 1 else f"{rarest_sp.index[0]} (+{len(rarest_sp)-1} more)"
        f3.metric("Rarest Birthday Visitor", rarest_label, delta=f"{rarest.min()} detection(s)", delta_color="off")


# Hand memory that pandas has freed back to the operating system. On Linux (Streamlit
# Cloud) glibc otherwise keeps it reserved, so the app's footprint only ever grows.
try:
    import ctypes
    ctypes.CDLL("libc.so.6").malloc_trim(0)
except (OSError, AttributeError):
    pass  # not Linux/glibc (e.g. a Mac), nothing to do
