"""
Web App Streamlit - Calcolatore Automatico FantaCeccotti 2026/2027
Supporta:
  1. Caricamento diretto del PDF delle formazioni da fmsReVo (tutte le partite, senza API key)
  2. Caricamento da screenshot (con Gemini API Key)
  3. Diretta Giornata live con distinzione automatica tra squadre gia' scese in campo e da giocare
  4. Interfaccia grafica Stile Gazzetta / Fantacalcio ottimizzata per mobile e desktop
Avvio: python -m streamlit run app.py
"""
from datetime import datetime
import html
import io
import os
import re
import pandas as pd
import streamlit as st
from rules import PlayerPerformance, TeamLineup, calculate_match
from scraper import (
    FANTAPIU3_URL,
    fetch_fantapiu3_votes,
    match_player_vote,
    parse_fantapiu3_csv,
    parse_fantapiu3_html,
    parse_pasted_text,
)

try:
    from screenshot_parser import parse_lineup_screenshot
except Exception:
    parse_lineup_screenshot = None

st.set_page_config(
    page_title="FantaCeccotti Live 2026/2027",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="auto",
)

# ==============================================================================
# STILE GAZZETTA / FANTACALCIO (CSS PERSONALIZZATO)
# ==============================================================================
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

:root {
    --gz-pink: #E91E63;
    --gz-pink-soft: #FCE4EC;
    --fc-navy: #0F2342;
    --fc-green: #00A651;
    --fc-green-soft: #E8F8EF;
    --fc-red: #D32F2F;
    --fc-red-soft: #FFEBEE;
    --fc-bg: #FCEAF0;
    --fc-card: #FFFFFF;
    --fc-border: #E2E8F0;
    --fc-muted: #64748B;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Sfondo generale Rosa Gazzetta chiarissimo */
.stApp {
    background-color: var(--fc-bg);
}
header[data-testid="stHeader"] {
    background-color: rgba(252, 234, 240, 0.92) !important;
}

/* Riduce padding superiore per mobile e desktop */
.block-container {
    padding-top: 4.2rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1180px;
}

/* Sidebar Blu Notte scuro (Stile Gazzetta Vera) */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0F2342 0%, #162E54 100%) !important;
    border-right: 3px solid var(--gz-pink) !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] h4,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color: #F8FAFC !important;
}
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: #CBD5E1 !important;
}
section[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.16) !important;
}
/* Tabs dentro la sidebar scura */
section[data-testid="stSidebar"] .stTabs [data-baseweb="tab-list"] {
    background-color: #172F57 !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    padding: 4px !important;
}
section[data-testid="stSidebar"] .stTabs [data-baseweb="tab"] {
    color: #CBD5E1 !important;
    font-size: 0.80rem !important;
    padding: 6px 10px !important;
}
section[data-testid="stSidebar"] .stTabs [aria-selected="true"] {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
}
/* Campi input, textarea e selectbox nella sidebar (sfondo bianco e testo blu notte ben leggibile) */
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea {
    background-color: #FFFFFF !important;
    color: #0F2342 !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F2342 !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[data-baseweb="select"] span,
section[data-testid="stSidebar"] div[data-baseweb="select"] div {
    color: #0F2342 !important;
}
/* File uploader dentro la sidebar scura */
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
    background-color: #18315A !important;
    border: 1px dashed #F48FB1 !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] div {
    color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
    border: none !important;
    font-weight: 700 !important;
}
/* Pulsanti nella sidebar */
section[data-testid="stSidebar"] div.stButton > button {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
}
section[data-testid="stSidebar"] div.stButton > button:hover {
    background-color: #C2185B !important;
}

/* Banner intestazione stile Gazzetta/Fantacalcio */
.fc-header {
    background: linear-gradient(135deg, #0F2342 0%, #1B3B6F 100%);
    border-top: 5px solid var(--gz-pink);
    border-radius: 14px;
    padding: 18px 22px;
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 18px;
    box-shadow: 0 6px 18px rgba(15, 35, 66, 0.14);
}
.fc-header-left {
    display: flex;
    align-items: center;
    gap: 12px;
}
.fc-header-title {
    font-size: 1.45rem;
    font-weight: 900;
    letter-spacing: -0.02em;
    line-height: 1.15;
    margin: 0;
    color: #FFFFFF;
}
.fc-header-sub {
    font-size: 0.82rem;
    color: #CBD5E1;
    font-weight: 500;
    margin-top: 2px;
}
.fc-live-pill {
    background-color: var(--gz-pink);
    color: #FFFFFF;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    padding: 5px 11px;
    border-radius: 999px;
    text-transform: uppercase;
    box-shadow: 0 2px 8px rgba(233, 30, 99, 0.35);
}

/* Tabs in stile sportivo */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background-color: #FFFFFF;
    padding: 6px;
    border-radius: 12px;
    border: 1px solid var(--fc-border);
    margin-bottom: 14px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 700;
    color: var(--fc-navy);
    background-color: transparent;
}
.stTabs [aria-selected="true"] {
    background-color: var(--gz-pink-soft) !important;
    color: var(--gz-pink) !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    display: none;
}

/* Pulsanti primari in verde Fantacalcio */
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #00A651 0%, #008A43 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    padding: 0.55rem 1.1rem !important;
    box-shadow: 0 4px 12px rgba(0, 166, 81, 0.25) !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease !important;
}
div.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(0, 166, 81, 0.32) !important;
}

/* Info bar aggiornamento live */
.fc-status-bar {
    background-color: #FFFFFF;
    border: 1px solid var(--fc-border);
    border-left: 4px solid var(--gz-pink);
    border-radius: 10px;
    padding: 9px 14px;
    font-size: 0.84rem;
    color: #334155;
    margin: 8px 0 14px 0;
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
}

/* Card Partita stile Tabellone TV */
.fc-match-card {
    background-color: var(--fc-card);
    border: 1px solid var(--fc-border);
    border-top: 3px solid var(--fc-navy);
    border-radius: 14px;
    padding: 16px 18px 14px 18px;
    margin-bottom: 8px;
    box-shadow: 0 3px 10px rgba(15, 35, 66, 0.05);
}
.fc-match-grid {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 12px;
}
.fc-team-home {
    text-align: right;
}
.fc-team-away {
    text-align: left;
}
.fc-team-name {
    font-size: 1.32rem;
    font-weight: 900;
    color: var(--fc-navy);
    line-height: 1.18;
}
.fc-team-pts {
    display: inline-block;
    margin-top: 6px;
    font-size: 0.92rem;
    font-weight: 700;
    color: #334155;
    background: #F1F5F9;
    padding: 3px 10px;
    border-radius: 999px;
    white-space: nowrap;
}
.fc-score-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
}
.fc-score-pill {
    background: linear-gradient(135deg, #0F2342 0%, #1E3A6D 100%);
    color: #FFFFFF;
    font-size: 1.85rem;
    font-weight: 900;
    letter-spacing: 0.06em;
    padding: 8px 20px;
    border-radius: 12px;
    border-bottom: 3px solid var(--gz-pink);
    min-width: 96px;
    text-align: center;
}
.fc-rule-tag {
    font-size: 0.70rem;
    color: var(--fc-muted);
    margin-top: 5px;
    font-weight: 600;
    text-align: center;
}

/* Barra avanzamento giocati */
.fc-progress-row {
    display: grid;
    grid-template-columns: 1fr 20px 1fr;
    align-items: center;
    gap: 8px;
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px dashed #E2E8F0;
}
.fc-prog-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
}
.fc-prog-wrap.home {
    flex-direction: row-reverse;
}
.fc-prog-track {
    flex: 1;
    height: 7px;
    background-color: #E2E8F0;
    border-radius: 999px;
    overflow: hidden;
}
.fc-prog-fill {
    height: 100%;
    background: linear-gradient(90deg, #00A651, #10B981);
    border-radius: 999px;
}
.fc-prog-wrap.home .fc-prog-fill {
    margin-left: auto;
}
.fc-prog-label {
    font-size: 0.74rem;
    font-weight: 700;
    color: var(--fc-muted);
    white-space: nowrap;
}

/* Tabellino Pagelle stile Gazzetta / Fantacalcio */
.fc-table-wrap {
    background: #FFFFFF;
    border: 1px solid var(--fc-border);
    border-radius: 12px;
    overflow: hidden;
    margin-bottom: 10px;
}
.fc-table-hdr {
    background: #0F2342;
    color: #FFFFFF;
    font-size: 0.86rem;
    font-weight: 800;
    padding: 8px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.fc-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.84rem;
}
.fc-table th {
    background: #F8FAFC;
    color: var(--fc-muted);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-weight: 700;
    padding: 7px 8px;
    text-align: left;
    border-bottom: 1px solid var(--fc-border);
}
.fc-table th.num, .fc-table td.num {
    text-align: center;
}
.fc-table td {
    padding: 7px 8px;
    border-bottom: 1px solid #F1F5F9;
    color: #1E293B;
    vertical-align: middle;
}
.fc-table tr:last-child td {
    border-bottom: none;
}
.fc-table tr:nth-child(even) td {
    background-color: #FAFBFC;
}

/* Badge Ruoli Fantacalcio */
.fc-role {
    display: inline-block;
    width: 24px;
    height: 24px;
    line-height: 24px;
    text-align: center;
    border-radius: 6px;
    font-weight: 800;
    font-size: 0.74rem;
    color: #FFFFFF;
}
.fc-role-P { background-color: #F59E0B; }
.fc-role-D { background-color: #10B981; }
.fc-role-C { background-color: #2563EB; }
.fc-role-A { background-color: #EF4444; }

.fc-player-name {
    font-weight: 700;
    color: var(--fc-navy);
}
.fc-player-note {
    display: block;
    font-size: 0.71rem;
    color: var(--fc-muted);
    font-weight: 500;
    margin-top: 1px;
}

/* Voti & Bonus colorati */
.fc-voto-ok { color: #059669; font-weight: 700; }
.fc-voto-bad { color: #DC2626; font-weight: 700; }
.fc-voto-na { color: #94A3B8; font-weight: 600; }

.fc-bm-pos {
    background: var(--fc-green-soft);
    color: #047857;
    font-weight: 800;
    font-size: 0.76rem;
    padding: 2px 6px;
    border-radius: 6px;
}
.fc-bm-neg {
    background: var(--fc-red-soft);
    color: #B91C1C;
    font-weight: 800;
    font-size: 0.76rem;
    padding: 2px 6px;
    border-radius: 6px;
}
.fc-tot-cell {
    font-weight: 900;
    color: var(--fc-navy);
    font-size: 0.88rem;
}

/* Tabella Riepilogo Modificatori */
.fc-summary-table {
    width: 100%;
    border-collapse: collapse;
    background: #FFFFFF;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid var(--fc-border);
    font-size: 0.88rem;
}
.fc-summary-table th {
    background: #0F2342;
    color: #FFFFFF;
    padding: 9px 12px;
    text-align: left;
    font-weight: 700;
}
.fc-summary-table th.num, .fc-summary-table td.num {
    text-align: right;
}
.fc-summary-table td {
    padding: 8px 12px;
    border-bottom: 1px solid #F1F5F9;
    color: #1E293B;
}
.fc-summary-table tr.fc-total-row td {
    background: var(--gz-pink-soft);
    color: var(--fc-navy);
    font-weight: 900;
    font-size: 0.96rem;
    border-top: 2px solid var(--gz-pink);
}

/* Expander più puliti */
details {
    background-color: #FFFFFF !important;
    border: 1px solid var(--fc-border) !important;
    border-radius: 10px !important;
}

/* Ottimizzazione smartphone */
@media (max-width: 640px) {
    .fc-header {
        padding: 14px 16px;
    }
    .fc-header-title {
        font-size: 1.18rem;
    }
    .fc-match-card {
        padding: 13px 12px;
    }
    .fc-team-name {
        font-size: 1.12rem;
    }
    .fc-team-pts {
        font-size: 0.85rem;
    }
    .fc-score-pill {
        font-size: 1.55rem;
        padding: 6px 14px;
        min-width: 78px;
    }
    .fc-table {
        font-size: 0.78rem;
    }
    .fc-table td, .fc-table th {
        padding: 6px 5px;
    }
}

/* Striscia mascotte ufficiale sotto al titolo */
.fc-mascot-strip {
    background: #FFFFFF;
    border: 1px dashed #F48FB1;
    border-radius: 10px;
    padding: 6px 12px;
    text-align: center;
    font-size: 1.18rem;
    letter-spacing: 0.35rem;
    margin-top: -10px;
    margin-bottom: 14px;
    box-shadow: 0 2px 6px rgba(15, 35, 66, 0.05);
}
@media (max-width: 640px) {
    .fc-mascot-strip {
        font-size: 0.98rem;
        letter-spacing: 0.2rem;
    }
}

</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.markdown(
    """
    <div class="fc-header">
        <div class="fc-header-left">
            <div style="font-size: 1.8rem; line-height: 1;">⚽</div>
            <div>
                <div class="fc-header-title">FANTACECCOTTI 2026/2027</div>
                <div class="fc-header-sub">Diretta Live &amp; Calcolatore Ufficiale della Lega</div>
            </div>
        </div>
        <div class="fc-live-pill">● MATCHDAY LIVE</div>
    </div>
    """,
    unsafe_allow_html=True,
)

DEFAULT_DATA = {
    "home_name": "Mainagionni FC",
    "away_name": "AS Trippy",
    "home_starters": [
        {"name": "Svilar", "role": "P", "team": "ROM"},
        {"name": "Akanji", "role": "D", "team": "INT"},
        {"name": "Oyono", "role": "D", "team": "FRO"},
        {"name": "Provstgaard", "role": "D", "team": "LAZ"},
        {"name": "Leite", "role": "D", "team": "LAZ"},
        {"name": "Kone", "role": "C", "team": "ROM"},
        {"name": "Rovella", "role": "C", "team": "LAZ"},
        {"name": "Kessie", "role": "C", "team": "ATA"},
        {"name": "De Ketelaere", "role": "A", "team": "ATA"},
        {"name": "Esposito F", "role": "A", "team": "INT"},
        {"name": "Lang", "role": "A", "team": "NAP"},
    ],
    "home_bench": [],
    "away_starters": [
        {"name": "Butez", "role": "P", "team": "COM"},
        {"name": "Coco", "role": "D", "team": "TOR"},
        {"name": "Pavlovic", "role": "D", "team": "MIL"},
        {"name": "Theate", "role": "D", "team": "BOL"},
        {"name": "Cristante", "role": "C", "team": "ROM"},
        {"name": "Da Cunha", "role": "C", "team": "COM"},
        {"name": "Rabiot", "role": "C", "team": "JUV"},
        {"name": "Moreira", "role": "C", "team": "GEN"},
        {"name": "Ghedjemis", "role": "A", "team": "FRO"},
        {"name": "Thuram", "role": "A", "team": "INT"},
        {"name": "Diao", "role": "A", "team": "COM"},
    ],
    "away_bench": [],
}


def _clean_player_name(raw_name: str) -> str:
    """Normalizza i nomi del PDF fmsReVo (es. 'Esposito F. P.' -> 'Esposito F')."""
    name = re.sub(r"\s+", " ", raw_name).strip()
    name = re.split(r"\s{2,}|\s+\d+(?:[.,]\d+)?\b", name)[0].strip()
    name = re.sub(r"\s+([A-Za-z])\.(?:\s+[A-Za-z]\.)*$", r" \1", name)
    name = name.replace("'", " ").strip()
    name = re.sub(r"\s+", " ", name)
    return name


def parse_fmsrevo_pdf(pdf_bytes: bytes):
    """Estrae tutte le partite (casa, trasferta, titolari e panchine) dal PDF fmsReVo."""
    try:
        import pypdf
    except ImportError as exc:
        raise RuntimeError(
            "Libreria 'pypdf' non installata. Apri il terminale ed esegui: pip install pypdf"
        ) from exc

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    matches = []
    player_re = re.compile(r"^\s*([PDCA])\*?\s+([A-Z]{2,4})\s+(.+?)\s*$")

    for page_idx, page in enumerate(reader.pages):
        text = page.extract_text(extraction_mode="layout") or ""
        lines = text.splitlines()

        split_idx = None
        for line in lines:
            m_bench = [m.start() for m in re.finditer(r"\bpanchina\b", line, flags=re.IGNORECASE)]
            if len(m_bench) >= 2:
                split_idx = m_bench[1] - 2
                break
        if split_idx is None:
            for line in lines:
                m_hdr = [m.start() for m in re.finditer(r"\bGiocatore\b", line, flags=re.IGNORECASE)]
                if len(m_hdr) >= 2:
                    sub = line[:m_hdr[1]]
                    m_r = list(re.finditer(r"\bR\b", sub))
                    if len(m_r) >= 2:
                        split_idx = m_r[-1].start() - 2
                        break
        if split_idx is None:
            max_len = max((len(l) for l in lines), default=120)
            split_idx = max_len // 2

        home_name = f"Casa {page_idx + 1}"
        away_name = f"Trasferta {page_idx + 1}"

        fm_line_idx = None
        for idx, line in enumerate(lines):
            if "FantaMister:" in line:
                fm_line_idx = idx
                break
        if fm_line_idx is not None:
            for idx in range(fm_line_idx - 1, -1, -1):
                raw_line = lines[idx]
                if raw_line.strip():
                    left_part = raw_line[:split_idx].strip()
                    right_part = raw_line[split_idx:].strip()
                    if left_part:
                        home_name = left_part
                    if right_part:
                        away_name = right_part
                    break

        home_starters, home_bench = [], []
        away_starters, away_bench = [], []
        in_bench = False
        in_players = False

        for line in lines:
            if "Giocatore" in line and "Media" in line:
                in_players = True
                continue
            if not in_players:
                continue
            if "Parziale squadra" in line:
                break
            if re.search(r"\bpanchina\b", line, flags=re.IGNORECASE):
                in_bench = True
                continue

            left_chunk = line[:split_idx]
            right_chunk = line[split_idx:]

            m_left = player_re.match(left_chunk)
            if m_left:
                p_obj = {
                    "name": _clean_player_name(m_left.group(3)),
                    "role": m_left.group(1).strip(),
                    "team": m_left.group(2).strip(),
                }
                if in_bench:
                    home_bench.append(p_obj)
                else:
                    home_starters.append(p_obj)

            m_right = player_re.match(right_chunk)
            if m_right:
                p_obj = {
                    "name": _clean_player_name(m_right.group(3)),
                    "role": m_right.group(1).strip(),
                    "team": m_right.group(2).strip(),
                }
                if in_bench:
                    away_bench.append(p_obj)
                else:
                    away_starters.append(p_obj)

        if home_starters or away_starters:
            matches.append({
                "page": page_idx + 1,
                "label": f"{page_idx + 1}. {home_name} vs {away_name}",
                "home_name": home_name,
                "away_name": away_name,
                "home_starters": home_starters,
                "home_bench": home_bench,
                "away_starters": away_starters,
                "away_bench": away_bench,
            })

    return matches


if "match_data" not in st.session_state:
    st.session_state.match_data = DEFAULT_DATA
if "votes_db" not in st.session_state:
    st.session_state.votes_db = {}
if "pdf_matches" not in st.session_state:
    st.session_state.pdf_matches = []
if "pdf_file_id" not in st.session_state:
    st.session_state.pdf_file_id = None
if "selected_match_label" not in st.session_state:
    st.session_state.selected_match_label = None
if "editor_version" not in st.session_state:
    st.session_state.editor_version = 0
if "last_live_update" not in st.session_state:
    st.session_state.last_live_update = None

with st.sidebar:
    st.markdown("### 1. Carica Formazioni")

    tab_pdf, tab_screen = st.tabs(["📄 Da PDF (fmsReVo)", "🖼️ Screenshot"])

    with tab_pdf:
        st.caption("Carica il PDF delle formazioni consegnate da fmsReVo (senza API key).")
        uploaded_pdf = st.file_uploader("Carica PDF giornata (.pdf)", type=["pdf"], key="pdf_uploader")

        if uploaded_pdf is not None:
            current_file_id = f"{uploaded_pdf.name}_{uploaded_pdf.size}"
            if st.session_state.pdf_file_id != current_file_id:
                try:
                    extracted = parse_fmsrevo_pdf(uploaded_pdf.getvalue())
                    if not extracted:
                        st.error("Nessuna partita trovata nel PDF. Verifica che sia il PDF di fmsReVo.")
                    else:
                        st.session_state.pdf_matches = extracted
                        st.session_state.pdf_file_id = current_file_id
                        st.session_state.selected_match_label = extracted[0]["label"]
                        st.session_state.match_data = extracted[0]
                        st.session_state.editor_version += 1
                        st.success(f"Trovate {len(extracted)} partite nel PDF!")
                except Exception as e:
                    st.error(f"Errore lettura PDF: {e}")

        if st.session_state.pdf_matches:
            labels = [m["label"] for m in st.session_state.pdf_matches]
            default_idx = (
                labels.index(st.session_state.selected_match_label)
                if st.session_state.selected_match_label in labels
                else 0
            )
            chosen_label = st.selectbox(
                "Scegli la partita (scheda Dettaglio)",
                options=labels,
                index=default_idx,
                key="pdf_match_selector",
            )
            if chosen_label != st.session_state.selected_match_label:
                chosen_match = next(m for m in st.session_state.pdf_matches if m["label"] == chosen_label)
                st.session_state.selected_match_label = chosen_label
                st.session_state.match_data = chosen_match
                st.session_state.editor_version += 1
                st.rerun()

    with tab_screen:
        api_key = st.text_input(
            "Gemini API Key (per screenshot)",
            type="password",
            value=os.getenv("GEMINI_API_KEY", ""),
        )
        uploaded_img = st.file_uploader("Screenshot partita (fmsReVo)", type=["png", "jpg", "jpeg"])
        if uploaded_img and st.button("Estrai formazioni da screenshot"):
            if parse_lineup_screenshot is None:
                st.error("File screenshot_parser.py non trovato nella cartella dell'app.")
            else:
                try:
                    with st.spinner("Lettura screenshot in corso..."):
                        st.session_state.match_data = parse_lineup_screenshot(uploaded_img, api_key)
                        st.session_state.editor_version += 1
                    st.success("Formazioni estratte dallo screenshot!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Errore lettura screenshot: {e}")

    st.divider()
    st.markdown("### 2. Carica Voti Fantapiu3")

    tab_url, tab_file, tab_paste = st.tabs(["Da URL", "File HTML/CSV", "Incolla"])

    with tab_url:
        url = st.text_input("URL Fantapiu3", value=FANTAPIU3_URL)
        if st.button("Scarica voti dal sito"):
            try:
                with st.spinner("Scaricamento voti..."):
                    st.session_state.votes_db = fetch_fantapiu3_votes(url)
                    st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
                    st.session_state.editor_version += 1
                if len(st.session_state.votes_db) == 0:
                    st.warning("0 giocatori trovati. Prova la scheda 'File HTML/CSV'.")
                else:
                    st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")
            except Exception as e:
                st.error(f"Errore scraping: {e}")

    with tab_file:
        st.caption(
            "Apri la pagina Fantapiu3 nel browser, premi **Ctrl+S** (Pagina Web, solo HTML) "
            "e caricala qui, oppure carica il **CSV** dalla sezione Download."
        )
        uploaded_votes = st.file_uploader("Carica file .html o .csv", type=["html", "htm", "csv", "txt"])
        if uploaded_votes and st.button("Importa voti dal file"):
            try:
                raw_bytes = uploaded_votes.read()
                if uploaded_votes.name.lower().endswith((".html", ".htm")):
                    st.session_state.votes_db = parse_fantapiu3_html(raw_bytes.decode("utf-8", errors="replace"))
                else:
                    st.session_state.votes_db = parse_fantapiu3_csv(raw_bytes)
                st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
                st.session_state.editor_version += 1
                st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")
            except Exception as e:
                st.error(f"Errore lettura file: {e}")

    with tab_paste:
        pasted_txt = st.text_area("Incolla qui i voti copiati dal sito (Ctrl+C / Ctrl+V)", height=120)
        if st.button("Importa voti incollati"):
            st.session_state.votes_db = parse_pasted_text(pasted_txt)
            st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
            st.session_state.editor_version += 1
            st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")

    st.divider()
    st.markdown("### 3. Opzioni")
    campo_neutro = st.checkbox("Campo neutro (senza +2 casa)", value=False)
    default_six = st.checkbox("6 d'ufficio ai giocatori non trovati (Dettaglio)", value=False)
    show_mascots = st.checkbox("🐗 Striscia mascotte sotto al titolo", value=True)


# Mappa nomi tra fmsReVo (PDF/screenshot) e Fantapiu3.
# Se in futuro un altro giocatore non aggancia il voto, aggiungilo qui in minuscolo.
PLAYER_NAME_ALIASES = {
    "paz n": "Nico Paz",
    "paz": "Nico Paz",
    "ramon j": "Jacobo R",
    "ramon": "Jacobo R",
    "goncalves p": "Pedro Goncalves",
    "couto y": "Yan Couto",
    "zambo anguissa a": "Anguissa",
    "leite d": "Diogo Leite",
    "mangas r": "Chaby Mangas",
}


def _resolve_vote_lookup_name(name: str) -> str:
    """Converte il nome fmsReVo nel nome usato su Fantapiu3 se presente negli alias."""
    norm = re.sub(r"[.']", "", name or "").strip().lower()
    norm = re.sub(r"\s+", " ", norm)
    return PLAYER_NAME_ALIASES.get(norm, name)


def _get_teams_with_votes(pdf_matches, votes_db) -> set:
    """Restituisce le sigle delle squadre di Serie A gia' scese in campo.
    Richiede almeno 2 giocatori distinti con voto (o tutti se la squadra ha 1 solo giocatore nel PDF)
    per evitare falsi positivi da omonimie con squadre che hanno gia' giocato.
    """
    if not votes_db:
        return set()
    team_players = {}
    team_voted = {}
    for m in pdf_matches:
        for group_key in ("home_starters", "home_bench", "away_starters", "away_bench"):
            for p in m.get(group_key, []):
                team = (p.get("team") or "").strip().upper()
                if not team:
                    continue
                pname = (p.get("name") or "").strip().lower()
                team_players.setdefault(team, set()).add(pname)
                lookup_name = _resolve_vote_lookup_name(p["name"])
                perf = match_player_vote(lookup_name, p["role"], votes_db, default_six_if_missing=False)
                if perf.voto is not None or perf.sv:
                    team_voted.setdefault(team, set()).add(pname)
    played_teams = set()
    for team, voted_set in team_voted.items():
        total_in_pdf = len(team_players.get(team, set()))
        min_needed = 1 if total_in_pdf <= 1 else 2
        if len(voted_set) >= min_needed:
            played_teams.add(team)
    return played_teams


def build_editor_df(players_list, votes_db, default_six_flag, played_teams=None):
    rows = []
    for p in players_list:
        lookup_name = _resolve_vote_lookup_name(p["name"])
        team = (p.get("team") or "").strip().upper()
        use_six = default_six_flag
        if use_six and played_teams is not None and team in played_teams:
            use_six = False
        perf = match_player_vote(lookup_name, p["role"], votes_db, default_six_if_missing=use_six)
        rows.append({
            "Giocatore": p["name"],
            "Ruolo": p["role"],
            "Voto": perf.voto,
            "S.V.": perf.sv,
            "GF": perf.gol_fatti,
            "GSR": perf.rigori_segnati,
            "ASS": perf.assist,
            "GS": perf.gol_subiti,
            "RP": perf.rigori_parati,
            "RS": perf.rigori_sbagliati,
            "AUT": perf.autogol,
            "AMM": perf.ammonito,
            "ESP": perf.espulso,
        })
    return pd.DataFrame(rows)


def df_to_performances(df: pd.DataFrame):
    perfs = []
    for _, r in df.iterrows():
        v = None if pd.isna(r["Voto"]) else float(r["Voto"])
        perfs.append(PlayerPerformance(
            name=str(r["Giocatore"]),
            role=str(r["Ruolo"]),
            voto=v,
            sv=bool(r["S.V."]),
            gol_fatti=int(r["GF"]),
            rigori_segnati=int(r["GSR"]),
            assist=int(r["ASS"]),
            gol_subiti=int(r["GS"]),
            rigori_parati=int(r["RP"]),
            rigori_sbagliati=int(r["RS"]),
            autogol=int(r["AUT"]),
            ammonito=bool(r["AMM"]),
            espulso=bool(r["ESP"]),
        ))
    return perfs


def _count_played(players_list, votes_db):
    """Conta quanti titolari hanno gia' un voto reale (o S.V.) su Fantapiu3."""
    df_real = build_editor_df(players_list, votes_db, False)
    played = 0
    for _, r in df_real.iterrows():
        if not pd.isna(r["Voto"]) or bool(r["S.V."]):
            played += 1
    return played


# ==============================================================================
# COMPONENTI GRAFICI HTML (STILE GAZZETTA / FANTACALCIO)
# ==============================================================================
def _compact_html(raw: str) -> str:
    """Rimuove l'indentazione a inizio riga per evitare che Markdown la tratti come blocco di codice."""
    return "\n".join(line.strip() for line in raw.splitlines() if line.strip())

def render_match_card_html(res, h_played=None, a_played=None) -> str:
    h_name = html.escape(str(res["home_name"]))
    a_name = html.escape(str(res["away_name"]))
    h_tot = f"{res['home']['totale']:.2f}"
    a_tot = f"{res['away']['totale']:.2f}"
    g_h = res["goals_home"]
    g_a = res["goals_away"]
    rule = html.escape(str(res["score_note"]))

    progress_html = ""
    if h_played is not None and a_played is not None:
        h_pct = min(100, int(round((h_played / 11) * 100)))
        a_pct = min(100, int(round((a_played / 11) * 100)))
        progress_html = f"""
        <div class="fc-progress-row">
            <div class="fc-prog-wrap home">
                <span class="fc-prog-label">{h_played}/11 giocati</span>
                <div class="fc-prog-track"><div class="fc-prog-fill" style="width:{h_pct}%;"></div></div>
            </div>
            <div style="text-align:center; font-size:0.7rem; color:#94A3B8; font-weight:700;">⏱</div>
            <div class="fc-prog-wrap away">
                <span class="fc-prog-label">{a_played}/11 giocati</span>
                <div class="fc-prog-track"><div class="fc-prog-fill" style="width:{a_pct}%;"></div></div>
            </div>
        </div>
        """

    return _compact_html(f"""
    <div class="fc-match-card">
        <div class="fc-match-grid">
            <div class="fc-team-home">
                <div class="fc-team-name">{h_name}</div>
                <div class="fc-team-pts">🏠 {h_tot} pt</div>
            </div>
            <div class="fc-score-box">
                <div class="fc-score-pill">{g_h} - {g_a}</div>
                <div class="fc-rule-tag">{rule}</div>
            </div>
            <div class="fc-team-away">
                <div class="fc-team-name">{a_name}</div>
                <div class="fc-team-pts">✈️ {a_tot} pt</div>
            </div>
        </div>
        {progress_html}
    </div>
    """)


def render_lineup_table_html(team_title: str, total_pts: float, players) -> str:
    rows_html = []
    for p in players:
        role_raw = str(p.role).strip().upper()[:1]
        role_cls = f"fc-role-{role_raw}" if role_raw in ("P", "D", "C", "A") else "fc-role-C"
        name_esc = html.escape(str(p.name))
        note_html = f'<span class="fc-player-note">{html.escape(str(p.note))}</span>' if p.note else ""

        if p.is_riserva_ufficio or p.is_mancante:
            voto_html = '<span class="fc-voto-na">-</span>'
            bm_html = '<span class="fc-voto-na">-</span>'
        else:
            v_cls = "fc-voto-ok" if p.voto_puro >= 6.0 else "fc-voto-bad"
            voto_html = f'<span class="{v_cls}">{p.voto_puro:.1f}</span>'
            diff = round(p.totale - p.voto_puro, 2)
            if diff > 0:
                bm_html = f'<span class="fc-bm-pos">{diff:+.1f}</span>'
            elif diff < 0:
                bm_html = f'<span class="fc-bm-neg">{diff:+.1f}</span>'
            else:
                bm_html = '<span class="fc-voto-na">-</span>'

        tot_html = f'<span class="fc-tot-cell">{p.totale:.1f}</span>'

        rows_html.append(
            f"""
            <tr>
                <td class="num"><span class="fc-role {role_cls}">{html.escape(role_raw)}</span></td>
                <td><span class="fc-player-name">{name_esc}</span>{note_html}</td>
                <td class="num">{voto_html}</td>
                <td class="num">{bm_html}</td>
                <td class="num">{tot_html}</td>
            </tr>
            """
        )

    return _compact_html(f"""
    <div class="fc-table-wrap">
        <div class="fc-table-hdr">
            <span>{html.escape(team_title)}</span>
            <span style="color:#FCE4EC;">{total_pts:.2f} pt</span>
        </div>
        <table class="fc-table">
            <thead>
                <tr>
                    <th class="num" style="width:36px;">R</th>
                    <th>Giocatore</th>
                    <th class="num">Voto</th>
                    <th class="num">B/M</th>
                    <th class="num">Tot</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows_html)}
            </tbody>
        </table>
    </div>
    """)


def render_summary_table_html(res) -> str:
    h_name = html.escape(str(res["home_name"]))
    a_name = html.escape(str(res["away_name"]))
    rows = [
        ("Totale Base", f"{res['home']['base']:.2f}", f"{res['away']['base']:.2f}", False),
        ("Mod. Portiere", f"{res['home']['mod_portiere']:+.2f}", f"{res['away']['mod_portiere']:+.2f}", False),
        ("Mod. Difesa (ricevuto dall'avv.)", f"{res['home']['mod_difesa_ricevuto']:+.2f}", f"{res['away']['mod_difesa_ricevuto']:+.2f}", False),
        ("Mod. Centrocampo", f"{res['home']['mod_centrocampo']:+.2f}", f"{res['away']['mod_centrocampo']:+.2f}", False),
        ("Mod. Attacco", f"{res['home']['mod_attacco']:+.2f}", f"{res['away']['mod_attacco']:+.2f}", False),
        ("Fattore Campo", f"{res['home']['fattore_campo']:+.2f}", f"{res['away']['fattore_campo']:+.2f}", False),
        ("TOTALE FINALE", f"{res['home']['totale']:.2f}", f"{res['away']['totale']:.2f}", True),
    ]
    body = []
    for label, hv, av, is_tot in rows:
        cls = ' class="fc-total-row"' if is_tot else ""
        body.append(
            f"<tr{cls}><td>{html.escape(label)}</td><td class='num'>{hv}</td><td class='num'>{av}</td></tr>"
        )
    return _compact_html(f"""
    <table class="fc-summary-table">
        <thead>
            <tr>
                <th>Voce</th>
                <th class="num">🏠 {h_name}</th>
                <th class="num">✈️ {a_name}</th>
            </tr>
        </thead>
        <tbody>
            {"".join(body)}
        </tbody>
    </table>
    """)


# ==============================================================================
# INTERFACCIA PRINCIPALE A SCHEDE
# ==============================================================================

MASCOTS_HTML = """
<div class="fc-mascot-strip" title="Le mascotte ufficiali della FantaCeccotti">
    🐟 🐓 🐗 🍖 🌭 🥩 🥓 🌹 🐱
</div>
"""

if show_mascots:
    st.markdown(MASCOTS_HTML, unsafe_allow_html=True)

tab_live, tab_detail = st.tabs(["🔴 Diretta Giornata", "🧮 Dettaglio & Modifica Partita"])

with tab_live:
    if not st.session_state.pdf_matches:
        st.info(
            "Carica il PDF delle formazioni dalla barra laterale (icona **>>** in alto a sinistra da telefono) "
            "per vedere tutte le partite in diretta."
        )
    else:
        c_btn, c_opt = st.columns([1.2, 2])
        with c_btn:
            if st.button("🔄 Aggiorna Voti Live", type="primary", use_container_width=True):
                try:
                    with st.spinner("Scaricamento voti live da Fantapiu3..."):
                        st.session_state.votes_db = fetch_fantapiu3_votes(url)
                        st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
                        st.session_state.editor_version += 1
                    if len(st.session_state.votes_db) == 0:
                        st.warning("0 giocatori trovati su Fantapiu3. Verifica l'URL nella barra laterale.")
                    else:
                        st.rerun()
                except Exception as e:
                    st.error(f"Errore aggiornamento live: {e}")
        with c_opt:
            live_six = st.checkbox(
                "6 politico live a chi deve ancora scendere in campo",
                value=True,
                key="live_six_toggle",
            )

        if st.session_state.votes_db:
            ts = st.session_state.last_live_update or "caricati"
            st.markdown(
                f"""
                <div class="fc-status-bar">
                    <span>🕒 Ultimo aggiornamento: <strong>{html.escape(ts)}</strong></span>
                    <span>📋 Giocatori in archivio: <strong>{len(st.session_state.votes_db)}</strong></span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.warning("Nessun voto ancora caricato. Premi **Aggiorna Voti Live** qui sopra.")

        wa_lines = ["⚽ *DIRETTA FANTACECCOTTI*"]
        if st.session_state.last_live_update:
            wa_lines.append(f"_Aggiornamento ore {st.session_state.last_live_update}_")
        wa_lines.append("")

        played_teams = _get_teams_with_votes(st.session_state.pdf_matches, st.session_state.votes_db)

        for m in st.session_state.pdf_matches:
            df_hs = build_editor_df(m["home_starters"], st.session_state.votes_db, live_six, played_teams=played_teams)
            df_hb = build_editor_df(m["home_bench"], st.session_state.votes_db, live_six, played_teams=played_teams)
            df_as = build_editor_df(m["away_starters"], st.session_state.votes_db, live_six, played_teams=played_teams)
            df_ab = build_editor_df(m["away_bench"], st.session_state.votes_db, live_six, played_teams=played_teams)

            h_team = TeamLineup(m["home_name"], df_to_performances(df_hs), df_to_performances(df_hb))
            a_team = TeamLineup(m["away_name"], df_to_performances(df_as), df_to_performances(df_ab))
            res = calculate_match(h_team, a_team, campo_neutro=campo_neutro)

            h_played = _count_played(m["home_starters"], st.session_state.votes_db)
            a_played = _count_played(m["away_starters"], st.session_state.votes_db)

            wa_lines.append(
                f"• *{res['home_name']}* {res['goals_home']}-{res['goals_away']} *{res['away_name']}* "
                f"({res['home']['totale']:.2f} vs {res['away']['totale']:.2f})"
            )

            st.markdown(render_match_card_html(res, h_played=h_played, a_played=a_played), unsafe_allow_html=True)

            with st.expander(f"📋 Pagelle & Tabellino live — {res['home_name']} vs {res['away_name']}"):
                lc1, lc2 = st.columns(2)
                with lc1:
                    st.markdown(
                        render_lineup_table_html(f"🏠 {res['home_name']}", res["home"]["totale"], res["home"]["players"]),
                        unsafe_allow_html=True,
                    )
                with lc2:
                    st.markdown(
                        render_lineup_table_html(f"✈️ {res['away_name']}", res["away"]["totale"], res["away"]["players"]),
                        unsafe_allow_html=True,
                    )
                st.markdown(render_summary_table_html(res), unsafe_allow_html=True)

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        with st.expander("📲 Copia risultati per WhatsApp"):
            st.code("\n".join(wa_lines), language=None)

with tab_detail:
    md = st.session_state.match_data
    ed_v = st.session_state.editor_version
    col1, col2 = st.columns(2)

    with col1:
        st.subheader(f"🏠 {md['home_name']} (Titolari)")
        df_h_start = st.data_editor(
            build_editor_df(md["home_starters"], st.session_state.votes_db, default_six),
            key=f"h_start_{ed_v}",
            use_container_width=True,
        )
        with st.expander("Panchina Casa"):
            df_h_bench = st.data_editor(
                build_editor_df(md["home_bench"], st.session_state.votes_db, False),
                key=f"h_bench_{ed_v}",
                use_container_width=True,
            )

    with col2:
        st.subheader(f"✈️ {md['away_name']} (Titolari)")
        df_a_start = st.data_editor(
            build_editor_df(md["away_starters"], st.session_state.votes_db, default_six),
            key=f"a_start_{ed_v}",
            use_container_width=True,
        )
        with st.expander("Panchina Trasferta"):
            df_a_bench = st.data_editor(
                build_editor_df(md["away_bench"], st.session_state.votes_db, False),
                key=f"a_bench_{ed_v}",
                use_container_width=True,
            )

    if st.button("🧮 Calcola Risultato Finale", type="primary", use_container_width=True):
        home_team = TeamLineup(md["home_name"], df_to_performances(df_h_start), df_to_performances(df_h_bench))
        away_team = TeamLineup(md["away_name"], df_to_performances(df_a_start), df_to_performances(df_a_bench))

        res = calculate_match(home_team, away_team, campo_neutro=campo_neutro)

        st.markdown(render_match_card_html(res), unsafe_allow_html=True)

        st.subheader("📋 Formazioni definitive scese in campo")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st.markdown(
                render_lineup_table_html(f"🏠 {res['home_name']}", res["home"]["totale"], res["home"]["players"]),
                unsafe_allow_html=True,
            )
        with f_col2:
            st.markdown(
                render_lineup_table_html(f"✈️ {res['away_name']}", res["away"]["totale"], res["away"]["players"]),
                unsafe_allow_html=True,
            )

        st.subheader("📊 Riepilogo Punteggi e Modificatori")
        st.markdown(render_summary_table_html(res), unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            if res["home"]["logs"]:
                st.info("**Sostituzioni Casa:**\n" + "\n".join(f"- {x}" for x in res["home"]["logs"]))
        with c2:
            if res["away"]["logs"]:
                st.info("**Sostituzioni Trasferta:**\n" + "\n".join(f"- {x}" for x in res["away"]["logs"]))
