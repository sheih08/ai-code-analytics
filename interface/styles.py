"""Цвет каждой категории одинаков на всех экранах."""

import streamlit as st

COLORS = {"ai": "#6246D9", "human": "#109489", "unknown": "#98A5BB"}


def apply_styles() -> None:
    st.html("""
    <style>
    :root { --ink:#192338; --muted:#607089; --line:#E1E5EE; --violet:#6246D9; }
    .stApp {background:#f7f8fc; color:var(--ink); color-scheme:light}
    [data-testid="stHeader"] {background:transparent; height:2.6rem}
    [data-testid="stAppDeployButton"], [data-testid="stMainMenu"] {display:none}
    [data-testid="stMainBlockContainer"] {padding:2.25rem 3.2vw 3rem; max-width:1420px}
    [data-testid="stSidebar"] {background:white; border-right:1px solid var(--line); color:var(--ink)}
    [data-testid="stSidebarHeader"] {height:2.65rem;min-height:0;padding:0 1rem}
    [data-testid="stSidebarUserContent"] {padding:.1rem .75rem 1rem}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:0.45rem}
    [data-testid="stSidebar"] .stButton button {justify-content:flex-start; border:0;
        padding:.62rem .85rem; gap:.7rem; font-weight:550; border-radius:9px}
    [data-testid="stSidebar"] .stButton button[kind="secondary"] {background:white;color:#526078}
    [data-testid="stSidebar"] .stButton button:hover,
    [data-testid="stSidebar"] .stButton button[kind="primary"] {background:#eeeaff;color:#5638ce}
    [data-testid="stSidebar"] hr {margin:.75rem 0;border-color:var(--line)}
    .brand {display:flex;align-items:center;gap:12px;margin:0 0 1.25rem;font-weight:750;
        letter-spacing:-.7px;font-size:1.35rem}
    .brand i {background:var(--violet);color:white;display:flex;align-items:end;justify-content:center;
        gap:3px;padding:9px;border-radius:10px;width:36px;height:36px}
    .brand b {width:4px;background:white;border-radius:3px;height:9px}
    .brand b:nth-child(2) {height:17px}.brand b:last-child {height:13px}
    .topline,.pair,.heading {display:flex;align-items:center;justify-content:space-between;
        flex-wrap:wrap;gap:8px}
    .heading {font-weight:680;letter-spacing:-.3px;font-size:1.06rem;margin:0 0 2px}
    .topline strong {font-weight:740;font-size:clamp(1.6rem,2.4vw,2.2rem);letter-spacing:-1px}
    .demo {background:#fff3d8;color:#805015;padding:5px 10px;border:1px solid #f5da9e;
        border-radius:7px;font-size:.81rem;font-weight:550}
    .context {color:#57657e;margin:4px 0 7px;font-size:.9rem;overflow-wrap:anywhere}
    .context b {color:#28364c}.context span {margin:0 9px;color:#abb4c6}
    .caption {font-size:.84rem;color:var(--muted);font-weight:450}
    .dot {display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}
    [class*="st-key-panel_"] {background:white;border:1px solid var(--line);border-radius:16px;
        padding:1rem 1.25rem;box-shadow:0 2px 3px #162b5203;min-width:0}
    [class*="st-key-panel_card"] [data-testid="stVerticalBlock"] {gap:8px}
    .value {font-size:clamp(1.7rem,2.55vw,2.35rem);font-weight:720;letter-spacing:-1.1px;
        margin:.35rem 0 0;line-height:1.3}
    .track {height:6px;border-radius:4px;background:#eff1f6;overflow:hidden;margin:13px 0 0}
    .track div {height:100%;border-radius:4px}
    .pair {font-size:.9rem;line-height:1.9}
    .facts {display:flex;align-items:center;gap:1.5rem;flex-wrap:wrap;
        font-size:.9rem;color:var(--muted);margin:0 0 .25rem}
    .facts b {color:var(--ink);font-variant-numeric:tabular-nums;font-size:1.04rem}
    [class*="st-key-panel_card"] button {color:#5542bf;min-height:1.6rem;padding:0;
        border:none;background:transparent;justify-content:flex-start}
    [class*="st-key-panel_card"] button p {font-size:.88rem;font-weight:600}
    [class*="st-key-panel_card"] button:hover {color:#362296;text-decoration:underline}
    .stCaptionContainer, [data-testid="stCaptionContainer"] {color:var(--muted)}
    .stButton button,.stDownloadButton button {border-radius:9px}
    .stButton button[kind="primary"] {background:var(--violet);border-color:var(--violet)}
    @media(max-width:950px) {
        [data-testid="stMainBlockContainer"] {padding:3.3rem 1rem}
        [class*="st-key-panel_"] {padding:1rem}
        .facts {gap:.6rem 1.1rem}
    }
    </style>
    """)
