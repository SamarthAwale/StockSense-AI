"""Shared presentation helpers for the StockSense AI terminal."""

from __future__ import annotations

from typing import Any

import streamlit as st


COLORS = {
    "background": "#080D18", "sidebar": "#0D1422", "card": "#121D2E",
    "border": "#243248", "primary": "#3B82F6", "positive": "#22C55E",
    "negative": "#EF4444", "secondary": "#8B5CF6", "text": "#F8FAFC",
    "muted": "#94A3B8",
}


def inject_theme() -> None:
    st.markdown(
        f"""
        <style>
        :root {{ color-scheme: dark; }}
        .stApp {{ background: {COLORS['background']}; color: {COLORS['text']}; }}
        [data-testid="stSidebar"] {{ background: linear-gradient(180deg, #0D1422 0%, #0A111E 100%); border-right: 1px solid {COLORS['border']}; }}
        [data-testid="stSidebar"] > div:first-child {{ padding: 1.15rem .8rem 1.5rem; }}
        [data-testid="stSidebarNav"] {{ padding: .35rem .25rem 1rem; }}
        [data-testid="stSidebarNavItems"] {{ gap: .18rem; }}
        [data-testid="stSidebarNavSeparator"] {{ margin: .9rem 0 1rem; border-color: rgba(148,163,184,.2); }}
        [data-testid="stSidebarNavLink"] {{ min-height: 2.55rem; margin: .08rem 0; padding: .56rem .72rem; border: 1px solid transparent; border-radius: 11px; color: #B9C7DC; transition: background .18s ease, border-color .18s ease, color .18s ease, transform .18s ease; }}
        [data-testid="stSidebarNavLink"] p {{ font-size: .91rem; font-weight: 550; letter-spacing: .01em; }}
        [data-testid="stSidebarNavLink"]:hover {{ background: rgba(59,130,246,.11); border-color: rgba(59,130,246,.25); color: {COLORS['text']}; transform: translateX(2px); }}
        [data-testid="stSidebarNavLink"][aria-current="page"] {{ background: linear-gradient(135deg, rgba(59,130,246,.24), rgba(59,130,246,.10)); border-color: rgba(96,165,250,.35); color: #FFFFFF; box-shadow: inset 3px 0 0 {COLORS['primary']}, 0 7px 18px rgba(0,0,0,.15); }}
        [data-testid="stSidebarNavLink"][aria-current="page"] p {{ font-weight: 700; }}
        .block-container {{ max-width: 1500px; padding: 2rem 2.4rem 3.5rem; }}
        [data-testid="stHeader"] {{ background: transparent; }}
        h1, h2, h3, h4 {{ letter-spacing: -0.025em; }}
        h1 {{ font-weight: 760; font-size: clamp(1.8rem, 3vw, 2.6rem); }}
        h2, h3 {{ font-weight: 700; }}
        [data-testid="stMetric"] {{ background: linear-gradient(145deg, rgba(18,29,46,.98), rgba(13,20,34,.98)); border: 1px solid {COLORS['border']}; border-radius: 15px; padding: 16px 17px; box-shadow: 0 10px 28px rgba(0,0,0,.18); }}
        [data-testid="stMetricLabel"] {{ color: {COLORS['muted']}; }}
        [data-testid="stMetricValue"] {{ color: {COLORS['text']}; }}
        div[data-baseweb="select"] > div, .stTextInput > div > div, .stNumberInput > div > div, .stDateInput > div > div {{ background: #0D1422; border-color: {COLORS['border']}; border-radius: 10px; }}
        div[data-baseweb="select"] > div:hover, .stTextInput > div > div:focus-within, .stNumberInput > div > div:focus-within {{ border-color: rgba(96,165,250,.8); box-shadow: 0 0 0 1px rgba(59,130,246,.2); }}
        label {{ color: #CBD5E1 !important; font-weight: 550; }}
        button {{ border-radius: 9px !important; transition: transform .16s ease, box-shadow .16s ease, border-color .16s ease !important; }}
        button:hover {{ transform: translateY(-1px); box-shadow: 0 7px 16px rgba(0,0,0,.18); }}
        .terminal-eyebrow {{ color: {COLORS['primary']}; font-size: .74rem; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; margin-bottom: .25rem; }}
        .terminal-subtitle {{ color: {COLORS['muted']}; margin-top: -.45rem; }}
        .status-card {{ background: linear-gradient(135deg, rgba(18,29,46,.98), rgba(13,20,34,.98)); border: 1px solid {COLORS['border']}; border-radius: 15px; padding: 17px 19px; margin: 8px 0 18px; box-shadow: 0 10px 26px rgba(0,0,0,.14); }}
        .insight-card {{ background: linear-gradient(135deg, rgba(59,130,246,.15), rgba(139,92,246,.10)); border: 1px solid rgba(96,165,250,.24); border-radius: 15px; padding: 17px 19px; box-shadow: 0 10px 26px rgba(0,0,0,.12); }}
        .ss-topbar {{ display:flex; align-items:center; justify-content:space-between; gap:1rem; background:rgba(13,20,34,.88); border:1px solid {COLORS['border']}; border-radius:15px; padding:.8rem 1rem; margin-bottom:1rem; }}
        .ss-brand {{ display:flex; align-items:center; gap:.55rem; font-weight:750; letter-spacing:-.02em; }}
        .ss-brand-mark {{ width:28px; height:28px; display:grid; place-items:center; border-radius:9px; background:linear-gradient(135deg,#5C91F5,#42D392); color:#07101c; font-weight:900; }}
        .ss-topnav {{ color:{COLORS['muted']}; font-size:.82rem; display:flex; gap:1.1rem; }}
        .ss-topnav .active {{ color:{COLORS['text']}; background:rgba(92,145,245,.18); border:1px solid rgba(92,145,245,.3); border-radius:8px; padding:.35rem .6rem; }}
        .ss-card {{ background:linear-gradient(145deg,rgba(19,28,43,.98),rgba(13,20,34,.98)); border:1px solid {COLORS['border']}; border-radius:15px; padding:1rem 1.1rem; box-shadow:0 10px 28px rgba(0,0,0,.16); }}
        .ss-card-title {{ color:{COLORS['muted']}; font-size:.78rem; font-weight:650; letter-spacing:.02em; }}
        .ss-card-value {{ color:{COLORS['text']}; font-size:1.8rem; line-height:1.15; font-weight:760; margin:.25rem 0; }}
        .ss-pill {{ display:inline-block; border-radius:999px; padding:.22rem .52rem; font-size:.72rem; font-weight:700; }}
        .ss-pill-positive {{ color:#07101c; background:#42D392; }}
        .ss-pill-negative {{ color:#fff; background:#F05260; }}
        .ss-pill-neutral {{ color:#15120a; background:#E9BC59; }}
        .ss-mini {{ color:{COLORS['muted']}; font-size:.78rem; }}
        .muted {{ color: {COLORS['muted']}; }}
        button[kind="primary"] {{ background: linear-gradient(135deg, #3B82F6, #2563EB); border-color: #60A5FA; color: white; box-shadow: 0 7px 18px rgba(37,99,235,.2); }}
        [data-testid="stDataFrame"] {{ border: 1px solid {COLORS['border']}; border-radius: 13px; overflow: hidden; }}
        .stPlotlyChart {{ border: 1px solid {COLORS['border']}; border-radius: 14px; overflow: hidden; box-shadow: 0 9px 24px rgba(0,0,0,.12); }}
        hr {{ border-color: rgba(148,163,184,.18); }}
        @media (max-width: 760px) {{
            .block-container {{ padding: 1.25rem 1rem 2.5rem; }}
            [data-testid="stSidebar"] > div:first-child {{ padding: .75rem .55rem 1rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def brand_header(page: str, symbol: str | None = None) -> None:
    context = f" / {symbol}" if symbol else ""
    st.markdown('<div class="terminal-eyebrow">Financial Intelligence Terminal</div>', unsafe_allow_html=True)
    st.title(f"StockSense AI{context}")
    st.markdown(f'<div class="terminal-subtitle">Intelligent Markets. Explainable Decisions. <span class="muted">| {page}</span></div>', unsafe_allow_html=True)


def section_title(title: str, subtitle: str | None = None) -> None:
    st.markdown(f"### {title}", unsafe_allow_html=True)
    if subtitle:
        st.caption(subtitle)


def status_card(title: str, value: Any, detail: str = "", tone: str = "neutral") -> None:
    color = COLORS.get(tone, COLORS["primary"])
    st.markdown(f'<div class="status-card" style="border-left:4px solid {color}"><div class="muted">{title}</div><div style="font-size:1.35rem;font-weight:700">{value}</div><div class="muted">{detail}</div></div>', unsafe_allow_html=True)
