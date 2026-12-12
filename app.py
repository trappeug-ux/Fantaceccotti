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
    overflow: hidden;
}
.fc-match-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    align-items: center;
    gap: 12px;
}
.fc-team-home {
    display: flex;
    align-items: center;
    justify-content: flex-start;
    gap: 12px;
    text-align: left;
}
.fc-team-away {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    text-align: right;
}
.fc-team-info {
    display: flex;
    flex-direction: column;
}
.fc-team-home .fc-team-info {
    align-items: flex-start;
}
.fc-team-away .fc-team-info {
    align-items: flex-end;
}
.fc-team-logo {
    width: 56px;
    height: 56px;
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 2px 4px rgba(15, 35, 66, 0.14));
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
    white-space: nowrap;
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
        padding: 12px 10px;
    }
    .fc-match-grid {
        grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
        gap: 6px;
        align-items: center;
    }
    .fc-team-home {
        flex-direction: column;
        align-items: center;
        justify-content: flex-start;
        text-align: center;
        gap: 5px;
        min-width: 0;
    }
    .fc-team-away {
        flex-direction: column-reverse;
        align-items: center;
        justify-content: flex-start;
        text-align: center;
        gap: 5px;
        min-width: 0;
    }
    .fc-team-home .fc-team-info,
    .fc-team-away .fc-team-info {
        align-items: center;
        width: 100%;
        min-width: 0;
    }
    .fc-team-logo {
        width: 48px;
        height: 48px;
    }
    .fc-team-name {
        font-size: 0.94rem;
        line-height: 1.15;
        word-break: break-word;
    }
    .fc-team-pts {
        font-size: 0.76rem;
        padding: 2px 7px;
        margin-top: 3px;
    }
    .fc-score-pill {
        font-size: 1.35rem;
        padding: 6px 12px;
        min-width: 68px;
        letter-spacing: 0.04em;
        white-space: nowrap;
    }
    .fc-rule-tag {
        font-size: 0.64rem;
        max-width: 88px;
        line-height: 1.2;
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

TEAM_LOGOS_B64 = {
    "thyrus lm": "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",
    "real reali cf": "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",
    "mainagionni fc": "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",
    "linneo team": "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",
    "sdremmarina fc": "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",
    "revolution": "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",
    "s moro utd": "iVBORw0KGgoAAAANSUhEUgAAAEkAAABMCAYAAAAhvppvAAApt0lEQVR42sWcd5xd5Xnnv+97yj23zp3eNCONRtKgLiFRDbIoBoNN8dqQ4I2dODZ2sHcTb5zEaZu1s+sWJxs7ttdls7jEmGAwYLCppggJhJBAvc1oNKPp/c7t957yvvvHFeoCgcXu+Xz0l+685z2/85Tf83ue94jW+St4py6DgNnpEkq5OhoPi1A4RKDFeVnblIJ8tkQxX9R2yBRVyRiefmeeQ57vBYUQRC2Dcs5jZqKgly909Ydv8KkOe6SmChD4SN4+UIYQGFoxO1XAwuW293hcscLVs5NZCukiltQIIc4rIOaZHlKVSiitiUXDeBoCBRp9FlDAQBAyDVy3xNRUmSlP6vltvrj15gK/d1OamibNpk2O/s79VbyyO8AwDVFTEwHDwFeKNzMAgcCQIIKA2VQJzwv0ioWKT9w6y/XvKeFnNfc9ntQ/eTwqug9ntWmZNDRYQpomSksCNFq/8doSRbFQRkoXy6nGU8Hx35zqbqbymM2M6/pklTgyZGgAy9JUJQxhGMax32mtKbsBhYLSnldBq77aEysWKn3xMrjtmgnmz/PA0wgBGsFExuKJTQkeejbMq/sskc2jEwkpEgkHBAghK6hXboDWCqEF2VyJTNbXIROxuNPXt64v84Fr0rTWukihQYOwBUPDFvc/Xc0L2y12HZJiMmVptMayIBwWwrYNDHncVoIgIJf3KbtCay1YvtDj8LAQIcfGDDtnBiliCA73j+sP32DxrT8b5vHNMXZ0x+gdMugdlhRK8pgdO7aiKip0Y62moSagvSFgzbICF3Vlicc1gQdBINi236TncMB71gQ0zxFoA2Yyko1b47ywI8rLeyz29EhK5TO7iG1p5rf54pJlWq+/yOWqtWmaa8ocxYYNrwpqkwZLunyED4YJpZLgtZ44W/c4jEwYDE0YTM/CeEqKknscpIijdGerorlOsbzT5QNXzfD9h1r4b99xmTOnRviGdTJIphCMDE7o9ReFuPdLg8QjqmLiBhSLkpmMJJ03CbSJFAFhyycRVcTCmpCjEKZGlQVaCtJpg12HbF7rbWVb78XQdhFL6zexOvIrLl/mEo8rjJBGK8HQmEnPoMXQZJhS0SSVFWgg4hgkEyVa68t0tCram4qYlibwJIGQ7O0O8f0HbuSBpz+HY4/z4fd9jY++by8LOwuYho/0wbBAa3DLkClI0lmDomeidMUjEmGX+mqfSFgBUCqCacInv9zCvY9r5s5tFAU/OMGSPJex0Vn9y2+WuHHdLIf7LJQWhMOCuOMjLY00QevKglpJCAxcT1DISnJ5g7GsRfdAjO7RdqZj11I1/3LqxAhOPMKMbOPwxiepLz7K2q5u1i4OaK5TOJEA01RIoRFKIAVICVqAlhqlBL4PZd8km4mwc38NDz53Ob/e+HHGpy4DKm5hSQ8nvInrr3iQdaueY83iFB2teUJhF9NyEUIjheLEmK40BIFJIWeQyyukgM65Plt3O9zyuXqhZBQzbJ1gSVIzMZLSN63TfOvPJzBNGBhz+NlvFmBYPtXxIhFb4HolhGkS+GF8HUOJEIViNS6NlMwEhw6lWbSmnbalSVTeo1nU0tfXS7grRF1DO5uf6mamv4+6yAQNiRwtNSnaGovU2mVsq4xjlnCiFp4fIl+ymJl16BmMsfdwJ6/uv5L9PdeQyS9GYZ0SgCuRWSMQYpSq2CEWdrzGvOYDNNUcJBYuEg5lCNnq2N+UyhYjqbmUvVnuvHUrXe0K29b8+T838+NfaZpaqoWnxfHs5itBQ0NCPPhMQS/rrOEvPzZJc22ZcMzhoPVxyq21uDMzGCETM15HkJvGmx0lb8aoaoKq6hJ+Nsu7L3K46qbl6EDz8gOvEKgk1TrM4MF9dF3UzJ1/dxGzM0vo2TPD9t8M0TdmsaRlEWFRJjXYS2Z4P7u2tZLKLCFfqmJ6upVUZiFa1aOwzxy3pIuvK5lMCIjbCTpliL59t7FzTy0KgVIltMgiZOk4sKoGjeQPPnAXHc3bqK4K+NGjtfzvX0BLa1x4RzndSRQgMEyqqmzx/QcVt7w7rLvmFrjuwh7U+ABz17wbqV38wCOfHSfon8SKZKleEaN9aSM11TH27+5heDRNJp8nPZRny2vdzKvWTKdTTKVS1Gw7RPzqKF7gMafNpLg4xNT0LJH6GIG9kmjNpaTtXTz/3WUE/vJzIJQ+lvC4xNlIKqhlT2kVUbvE0vAO1omn2BteRbe/mDG3mSxxtE6gg5PXaG19hI/etJn6pMvIuMk37wkTiYERCuGritUZierGk/4oFgkxMprRtuVwzcV54iGXwaEiqdCVOLEI00NbmTyyCS9foibSiIyVaZpTh6FsSoFASJPR3gn2bR5HmBGwixREkUQ8SSQcIVzloAJF9lAKIxXFdGxGRnejy5L2roXo1F6e/VU7WjWegdOALT0MEZCUKS50XmaxvZu7Ql9libGdncHFzA/3soJtdMoDBFgkRJqImWNK1eOp0CkcL8VHbv1HbnvPNsKWz92PJLnnMYOW1mpxIns/jUyWgoDa2ph48DmXO94b1svmF+hqGmHj2DaOzDbSkBgi0ViDTEeJiASvbHiZGT+PQRWD3XkM4ZKZzTBnURth12W0+zC10Qa08MllPA7vGCMUd3CIkWiIMbBrhpyTpjx+iI7gXfghByG8szE/Gsxx5ph9JESai80NdIoDtHo9NIp+1jtPITTMMfuZF+yllmEOy8WY2mWnvPi05eprtvKeVa+SsEoMTFr89LGESCYtvFMqAvNMewlHI4wOefrJzTFWLSoyvy7Nlv6NZCMX09iVJD1ZxBcmY8UhQvVVDO/L4ciAmKmpSipa5zQQIovZWsfMoSqyo2k6lrQTq/PIjmcYG/QxElDbMktiiYHj19G94yCB8ojG25EnxI0TL63BUwZ1YgJfWDzj3ULOSNDJTpJqiricBSFZq56n0T+MEgZRmWG7fylZN3baequ6XmLxggnsEGzYEaf7iNCNzSFRVudQu3kKolFTvLLPIp2ThMM5nGAXNVUuHQvms2T1AuZeWINZZ1DIl3DyDsvndrJkbQMqUyKYKNL3UjdiUtIxby6zpRzDPQdJHejFxGfVumaipoefMei6cB4XrF5E+4J6Rg5ugEIKpZwzxp+YnWeWGl4ur+PV8qXs8VczSjsCcIXDgOpkkdhFR7CXMg4CjcJgWp/uulJOsnzBdpKJDEVX8uKrIWzLFP4ZCvAzWpJGE43Z7O/1xcEjjl7emaezucRQbYlUpogOSvTuHWSkv0x5vES0ro54rJ7J7GFIlZn1wzS2LcPMW5iZMSKWg1nQGHaSvtwUyRUuCVOwd1s/Na0O4XZNEFiUCy4ldwAh2k/bU0zmuMDeS1jn6Q86qWGS28wHWCo2UqVTPMUHyZLkCv0saZ3EEzYhyggUZU4HPRY5QtfccaK2YngixI6DBpGoJNCcG0gAwjCYmtLs7g1z0eI8LYksgzN99PfXMH4kTXYc6uss6lbXUNcU59DkPg4e2ksoqMYMXJZ1LGVs8jC7BvZh2HUkapuZyubY0zNAKQQddZ3MFCc4dDBJsxdmrDfNkks7KRXSaH36tiLkuEo+zpXyWR41b6dVdXMD9+MpjY+gKGNcL+7HDrJkqCZJigIx9rOGXm/Raes11AwyryWNE9J0D4QYmTCEEzVxeQsgKS3QWjA6ZaC0wLJ9rEkXuxyjmM9hhj0SrTGEFWc6m6WmzuLaNddQ9hXFqQCRKBKZAy3NjfgFhRXLoYfSxAckE72DmCELOymZGi0ScqpoXBXhyOhTBCkbrZedpjRoaTKt6zigF7NE7GQpL1HQgjJhJA6XqSdwKDJDAluXecG8mZB0GdEdNJkjpIIagqPliBRQXzNJdTKPYcLhIYtCQROKm6DUuYMUoDFtSGfBCwTRsEf3ngMM7krStKiNeQuTpFMp9m08QHpylnffcTVXLFyCaRlMF6eIkWDr5kFitSGqO6sYG5shyJVYPbeDfLbMTCaHUZMnGi3ROi+K5TUQW13DE798FCn/A8EpAXvar+EhfQeGvp12s5/P2UMs1qN42AQYWJRxdB6NZNZspFcsY5e7hpRfzbXhXxFoyf7y8mPlSG11jmjYRfkwNWuAEPiB5kxSl/lG4plt2WTzPp4vCNkKqfOkZrKsnVtPTV3A80/vZbo8jZk02NO9k8nvjRF34oxOpxABpPcdYTYo035BJ/FoiPG9RRJzmqhf0Mbk3m7SkyVqVicIR2zGnj1I0wVXU1ffALp42n5cZTOlGtAIpoIG7jU+waeNEerUIDkSBBgMGwuYE/SwmetolKMoJGNBK1Vk+IB13zGQABxrFNPI4QcVQ5BvID+ab8RoNYJcSREcjWaWHaW+uQs3CPHIv/6UobE+ulZcSNxzmU5l2XKgj73P97Og4zraF/nMqw4oD9fQ85rH2vX1rL65kcnBMTL5cZIdMSLBGoyyJLWhm1Cig83PvUzv9nGUrj3rfgB8bfJ48RbWRDbwO8ZPqWccgF8bl/Ft9fdszl9FZ2g/t4d+RLMc4qVgPWm/6ri6KQPCYYlhStxAoBQYpoazyH/mOUmmr8tIZolS8QhD3RFmp9tI1Bs4kQgy7TEzMoEX+Nz0+5/gwitvoG/vc1jpXrrmLSOvwoyP9+MJnyAIo3WJ7KyLqB2lraOVtvQyxtN5Xt7yHMtX30B1aA5T/pn30mYfocpMs8TYji9DfMR7jIvNF3iv+hlr/CfxnBCLzd18L/0ZvlH6a+6M/TOGV+bp0qeOhxJlUCp6BH5wTvq1+QZmRBAExMIGUgrcssCsijBnlcZmnKWReRQCE10sE6+qonqozPjUALVX2tx44ULu3ruH+mQct62TKjvK9OaDDEzsp6N5LraZoHapjxJFdmwZ4VCVgfZSzE6VEEKgTy2wTqj022Qf/936awxR5nOFb/OqexlbuIIfGH/B56N/wd/636CIjYyV+W7uL3i4+B95X+QhOoMeessLj61VDloJVBzLLFEVBxWIowrqW4pJ4Ho+yZiHY/uUPAtNmKgTR1qzuO4YRzb3M7a3zHvXXc0f3nkHP7n/39j53Dbut35BdPZZ2roa2b93J9ayD9G25AKCmSm6VIKxok3/0GGic0yqLzLJDOxgpK/ENdd/EjucIhv0APWn7SlkuuSNBK+JVdgUKONgSp9aOcEloS2slRsZ1w2M+i5XyYdIJRqpFeP0uAtPAghgejZKoWRhGppkXKGURAoDdYYXZJ69wpZoX+k5TRrbBLfsMzw8jYqN0jo3QcS2mF/TTNAwzLR1hN7UAWqcFCXbITWeYdXV17BiTgsFdpJJ1pGaPsTe3aPsnB0hcBV5UaR+SR3J2jrqnLXMWbsQ25Ko7h60Ns64p5IfYre/nG/af4ElFZ12NyHb5wPyR3xa/JhH9Ho+4n2ZvzE+TV4kmQnqmKCZjf61p601U06QL4dAQnU8wJBgCoX/Vsik1IqQjWipV9oNIFdqJFm3nvGUSz5WJB6KEJ0bZ1VsGYTKHEi9zOjUEBfMv4rJQoTB3oBWu5aRsRoaupKUvGkaV0SJJpLkJ8s4cYOJ4SzeeANLbvt9MsM9TG97jlUtq1AqctYooLAYcudRbc5yh/0TxkQDW9W7yYsH2cZ6NhSu5Y+SbbR6Qzzrvpe8Fz392QTMTNQzMh7F9WBxR4FELI5SwRkrtbPGLd/zaW3WellngVwRDqdqmXvpbay78S6U28RkzwT54iyJlQ5S2HjbS3hGHcmWBdTP0QwM7WLDS8+zbddz9B3cRXP7JUR1K1HXp70uQrPrkemZpmneQorZNAMbH6e1poui8s6htwcNcoQqnaaBEcrapqgNLpA7EWhGZQdd5jTXhh6lypg9A1GGVKqdQ/21FEqSuU0BXR2BLhXKnKllJ8/WAEynXZZ0KNobSpRci+GZKgZHCpTTeZqiy3Cnooy8OsKRnUcQNUWKQlKelaQPDzE2uI3RiXG27HiNycIEW359D8qVxJIrmEhDKuNycN8kkfA8Gtu7OLT5acYHRmhOLGRgduDsUskJV6+/iP/j/iFxpvmU8S0GRD2byuvRCJ4rXs9j/o18SnyVP3K+zSrzFYQ42Y9cbw69YwvIeyHqqj2WzffI5VxtngGlM4JkSUGp6OpLl5UIO4p0NopKLMeMRul+5TnGd71KVERxCg7TL88wscUjXXYRkTAj+Qx+n0nETVAdrqLFaaXeSZKbmcRUdSSjl5HPt0L1JSy+/H1EitPMHHgOEQSMTI4xMT4EqDcESGsItMmT3gd5MbieufTzI/cuflH8CBrBs94N/LX7dbQR5o/Nb7A+/ASGODUgR9lzZCXj09WYBly0zEVKLeS5Bu5ioczcVi2uWpvXZQ8ODsZxnRUsWt7FdJVHeqifqcMHidTNoT4SQVa3U5ocxWSCqkUtNEcWM9K3m3AszMjh3cRDDjE7hG/Y2G6chkQnVn2cIPDo3/xLTD9NtpTjxVcfoH7ZXKIiSfpNLEnryr9flT/IiNnCU6Wb8LRNjTPDXfb/JOnn8aTDd/w/YYN7PUqfbg/dPReye38Di9tHuXxFnqULovpAf1lEkuGTqIB5epo1GB6Z0R/8EHS2u0xNhjgwvRZ/0RUEIkR9xyri9Z0MDI1TkDkaWhdR9iAIdeDETUoZn2B+OwmnCsMyKPSNMN47gBs5hIfHcO8OmtsuoHnhaoQRZrwcZ7oQZXomTWs9JBcuQ72JJZ149Xmd9PudaH28YzJLDUvs/Tzuf4CfFj9+xuANkMks5bFN61h/US9tTVluurLMyzuVTtaETxLeTgOpXPCIhrW4/ZqMRmtGZhxmClFC6U0MbpzCNAR+sYAe3YJVmsWbmKSU10TNGoQ/Q/FwwCQlvHyOcHWSuDmBMifJ9G/AdWdxSlmCaZ9COI/phKmp0uhSlHBIMmdOguyhV2maN0qTtwjbzL+1YQ3ADSJskvXsDy4ib4aZx4Nn/b0fOByZDnF4yKKhBm5Zn+FfH64V2WwJOxo+Nv9wUpvbFJrxkVn9+zfB//zTYVJpSTpvMZaqRgcW2iujtUaKAGmUkaYGYVaImGWivKO1hJIoz0NadqUpaCiUUijtI4VR0YuOmr9pGfiAlBoDief6KOlgyQjijOrOG1+BqvTjXF8SsgKk8N+gqLAo+y6NyTGSMZ+mhoCv3t3Al/7VoLWtVrhHVcpjIAkExWwBSYmnvj2jO1pKzKQrfSwpNPoEyU4IkIZAIbBNTSKu0EqQzlWKRZSmKqYplgXFsiAaEVimJlcUCKGPtdCzOUHJFcSjikgUvJImnZMgBYmoJhpVuOXKuhV+I7AqMxC4HjihSsnr2BopK5V8viTQCmIxjfIhW5C43tmVDqWg7AqUhqqYJl+U3PpnzRwackRNQxhfqePuJpVHNu3pv72zzNLOIoOjRqWW0aAQFQZ2vKzD9yHsKAIlePgZgROCNUsEWoNpQO8wVMUllqnJFzWzWairqTzYpu2CVAauWKOJxyV9Q4JX92kWzROsXKQxDc3olOTZxwTLFsCKRRXw/EBQzlYAsU1JtiDIFxT7+zTVVTbZnEdVwqajxePxlyoTFZeuFNRUKaZm5FnlEH30xc/mBPOaPP7T7xa460umdoslIUN2pe8WNg0mxmb11Zco/sdnpsjlBUHwxoNQIVtQLEt++Ihi3+HKBMmiuRBxBIlowE2fgZyC9Tdb/Nu9knse97litcGTL2p+vVGze59k3yFY3qW4+yHNwJjkxZ0ax5Y0VBv8l39U5IqCZ16pzEetWQLZvODJlxQTM4KueZpfPq/Y0yuYSsH/ujdg4w645uKAnz+lefo5SSAUT23WtNQL2hqh5Io3Jam5kmTV0gLjkzZb9/hfSFZFvigtaTAyPK1rqwVf/NQMUdsnX3jzSTEpFeVSwPY9mmQM/vC2gGQCAqWZTJnEEpptOyB9wGNXt0sqrXl+q8/zr2p+9/cMvvVPkqIvuO8JQckT3HadwZwGSd+w4Os/USxeKPjG/zL4zO8IHn5OsKdXE4sGlN2KqwkBI5OaWMTi05+36Fyo+cj7Bdd+1KR3SHHH7ZrPf9Fkfqvg7ocF+aLAOgdhKAhAu/BXf5Bi6XyD8ZGUltlMFrTBF+/KsXRBmbFpE8N488UKRUFjneArnxVMpDSf/qJgaEwQjSpGJxU3rTNoqtN862ew+gLJRcskPQOC+a3QFQuoTwQsXqyPPfTX7vZ4fBPcejUcGdOsuzRCaMKnZYGgrlozPKHxtcb1wTIh5kA8AkqVkaNlpK8pFEGmApSGQh4SvmL1YgiFAvKlc6cVMxlJS73L3//RJLYthDRx+fqfZvng1RnGJwXnOm5oWTCeUpR9wR9/uDKCc+CIRTSuGRgTpLKa332v5plXFF3zNJ1zBB0tMD4meOJ5wX0PaJ59AZZ2GkQd+NpnDa65BB56Bm5eJ/nadwrs3Gvwrz8CKQwuXmrhmJKoI9iyGx7ZAAf7Jc31EDJAlg2KJQWqEhP7hzXbXtR8+98VSzokDTUCzz/HuUkB4zOS9WvKfP9vZrURj8a4em3hC4s7PQJfoNS5oWQa4Afw4g54dqvmoiVw9dpKsJzNOkSdgEuXQywiWbZAEASaZQtg8ULN3n7B0ITgfVdq1l2o8TxobRDMaQpRKgd8+AbF2Ixgd48mEhZ8+AaTxhqfsidoqYdMHvb2aS5ZJli/ViAQuErT2S6Y36TIZg2mUpDKaFZfILn1KonrSYJzNCZNxVotC3oHTUSyplFLLfjbT5T5/Zuy5PPg+RWLMo2zj3yqo1nMPOqaiagimxcUXUEkBLatyBcl1XFFOicxzUq6tW2FUqCCSnbM5CSRcCX1OnalW1EuC2qrFePTkmRcEQTHaUDEqaT81ylAJi8pu1BbpXB9g9mspL7aw/UMtFbEY5rUrMT1T0jQ4mzxqLJH09QkY5qHN8T4/LeqhJi3YCWZVBaUy3+/K6tvuyZHoSQqw1CGwDvFsrSuBE3H9DGlPmqeGq0rRYEUAqU1Odc69lZQICTHJmDDVoAlg2PC/qngF10TLSpTb0qffG9TasK2whSKQOmT1pBCUPIMir7AMo6vdzx7aWxDYckzm5TrSgJV4WjPbAvzl9+qEqmchekpTbK2ipnJFF/5cbVY1eXrFYuKHBqy2b8rTFVY4QXyhKaAxgscRrId5LzIGRhtBNtK0Ro9gCXFKb5emcQdzzczmZ+D1hKEAq0qcAoDrS3mJw9Q5UzhBhWuZskApSvkteAmGMstouiH0CcwckO6oBNEzWFaY714pwRXS2rQDqO5ucyWqiv3PYa+iSDDtZdsY8Fcn5Fxiy/fXSumZzU1DfEKmSz7AfFEBN8tkskLonHFwZEws7sC3nVBkWLJPCFgK0bS9fzguU/y7MBlGLJ88rCFH2FebQ8PfOg/4NjiJNXDNCojx89seQ/f2/YZvMBGiACt/aMgmWjlcN/tH2XZ/EEKnolEEw58fCRBSLCxbzXffeav6JlehGGUj1m2IQt4fpLfXf6/+crNX2V6yjiF1ylSxVp+vOFjPNrzXoQIjpNlHULSy7zmD7J21TQ9/RaFkiYSc/DUCQWuVuDYEA27oCtEcVHcpT3pQfkEXh8CDJ+IlcB1u87cgnIVKxtKldW9k9WrQBvUhpII3U4QOMc2emJHZEGDS0uLz/5DsGUsYHZGE7Z91q0UtNQ5RM0alJoD+rj7V7RpTUukhrZmjzbpnRyJbejLQtisIgjmHcti+uios8IgU4gB08QimpoqodPjCONUFcDzFVIYcFRCtdTRh/RPEVfOJUsoIDjlb43TGa6UlYfQVNrwmgxHZqbZ9bLg55th6ySkixA24EPTJiuarUqlebT9o18PVic0L3FPua8+iog6Pf6dcQbTPBrdlTxdKrEtiTg/52PejGUBJlIOY5o9CDWIr3tROgd6lK+/MMBYVtObOm4NZQ8e2qnY2jfDWC6NlGecbTgvV6COZsKjiel4gSs1hiEoeSbIipIy7YfAyJ/fHRhhTGcKw/wGqrQB3x9G6FkCPV2pByjx4sCZ/3S6EJAq7sa2nsI0FuPr+opxnKfTSU6o8lJKbqW8MsQpIBmmJJuDfMk8xiMKyoTz9rYEmILRUkD35MOU3CJaTxMEwVtaRek0rn8vhrgYIW6qTMWfj6Nh1hTxcAENFMuCbEEIaZziblKYuB7kcpVNJyIB44Zxsm+/zVNvxwJcVLGtz+XFgSH8NwEnWVvN8gtX01BTT/9gP3u276RcrMxSKtWPNH6DEGuRsgUV/PYgSfpIJlzQkCna5EsaQ1bC6gnuJsnntc7kKgPlzVWaEQBfgNBv33oAZEDGlfxsg8E/bAoYTJ19vUvXruIjH/84N773/ThhB8MwyWQz/PSee/jKl798FCiF4hGkvgVBy2kZ8u1cLa0j1FVVLGdqplLAVyVtAqVPOBGgK36453AIVRJ0NBbY0xJiLCtpSgZv0+00iAAk7BiFf9mi6Z85+9mzP7rzU3zpq18iFotj28en/+tqa7n+uuv5zdPPsOmFDUc51wrQzecleBsSktWHaGmouM3IlEMmg66plQJ1wuSJGwTEE5bYfcghlZVUxQNkSDOVs05L3We7kWmcpVoM4PJ6zYM3G/znKx1qq84cRy5b/26SyWq++cO7WXrBQi5cvYJPfPYz3PfYYwxOTDKTmmBl68V01D6N7z+MUkvOWza7bvWLxKpcvILg1f0hhCEp+MHpFCASlgxP+WJw3NLLFrlYScW+I3GWmaWTSeEZABKiogqcjTOZBlzQ5fKVriQOV/DPm8bw1L5jpGvZssu48brrkVJSHB5jJlckOzTKTCZLPpfjwO59rE/s54OXXctf/TrJkaPvN1C/fXazQ9u4YO44hoahSZMDA5JEwhKvW/xJqm847NDXr/S+wzbS1CxdWCIlITcleaNjs4F6A4Bev4vQkAOnUCJhrSdi/xmm7Dz2k8/96SdJJCoD6f/177/A9t27eemlzWzftYcv/+3fs3TxMsQJIrU6ek99HtJ/57wtrFmSxpCanuEIhweFiMetM7e5PQSGJXnw+SrKecHChhJ2u2bHbLhSjrzViBSAi8A1BXlHkg4bZMMevqEI9HUELAUkUkq27dhB2XWPhfvGZJKO+R2UikUisRiXXnwxjZEkXs6oFMbn6ZIiw7UXPcHctiyBEjy2MUqh6Got5Jmbk36gqG8IiY2vBew7HNLLFpZpnutycCTMqkKRmPnWoqQvBPvHLHrTitGCwUypErReOdKDCg6TrOmkkE/S1lrLvNbWk87Hep7HlldeYXhyktnxWV54+B4+tdIl8GzcwD5vINXVPMKNl79KxPAZGLF5YrMpqpMO7gkttNOk8XAkzPhoUT/wTJIVF4yzsrPIwEGbHWNhrpiXf0vZXxuCSWVy/yGXzb0uRzKv3/jfMOXLLFl4KcVyJx963/v4xJ13Eokcn0vylaJYdglyeX75q4cod2+jerli6jySfylH+MA1D3LhBTOYJjz+YpSDh4We1xESrn6DqZKiF5CsscX9v7HF7u4oNcmAZcvL9MkwY2n7HEdRK8HURnFNW5FvvQf+27WS6xdBXfh1EHo4tO9hQo5PpLaKQqnI1OQk+vUgIwRNDQ0A1CYTrJ7fwNyohuB8QVRm8fyfcMd7N5OMu/QP2/zo0TiJKluc0ymlSNxhbLSsv/9ggq9/tsAF84uMjpls6I5xXSINpjhnoESgqYv5fOwSWNcl+M5mg3tfhbGsz2w6y2svbccmgmlImpK1+L7L5VdeQVNrG3Oam2lubmH+onZGft5N1Bo+b2VSU/1W7rrtAVYsHEdpyd2PJtnbq2lscU77UsUZQQq0IF7liEc35LhqTVzf/p40K1cUeHY2xmtjYTrjGtN4C7s9Kl10JjX/6UqH8dlm/n3nDEpPA/DySy8yMjbMLe+/hcOHD/HrJx6nbd58/HKJuuZWJqZm8A4HNPoCzkOpVpXcxR03fof3rztILAobtkX5+VOGiMUdPH2OQ1wAoYiDIsT3HnDY0RNjTpPHmkuKTNRotk8I8u5bzDAKKMBcG7pqryccuhMpW4/998Dhfp597llWX/4uZiZn+MF3v0tTWxvDQ/38/J57+MXLI/ymW2F6HqZ8GwWlgGKgKKte3n/l9/nErU/S3JCnd9DhX+51mE5bhGNnTuFnP1uiNXY0wr7+QPzDj5T+wl0+i9tLhKVkYzlg1M8AZd4qNxBBGakbQf8eUtai9b+g9SAAe3fvJhSNcPWV7+aW37kdxwmzefPLpGYm0F4Z1680KDSVJoHmHHiSqMhXWVcyOFPg0kt+wZVXjbOwfZaxmRBf/1GcTdst4cSjlY/NvJWzJSDQwsAMxXhmixaRkNZ/80mfjlYfe90kef1Ncg9k6Rm4A63rzp07aQXaQ6kmguBjSFmDUl84BtRrL28hl0rzd1/7Kju3bmNkfJTAD2iMCDobIbBNAmWAqLjBG+pJEnBgfEry1EiYQnPADe86yIL2MpNpi3/4YRW/+I1BKJrAsMw3XOaNa7KQiRmO88sNYfGlH1TTP+rQ3lLkozfv5J8+91VuvPrviER28XY0Fa1rUep2tP4/wIpj2+np6eZ7//JN3nXpxYhinsD3mVNlsLL1eB2p1ZtYTwyKnuTZ/RHuH0wgFtlcfXWW+e1lJjM2//STJPc+bggjHBV2xHzDyuacErrtWECMX25AZHKG/vzHMqxdXOCai0ZZ2nkPv3rhGe7bcB2vvPoneN7RUsN5vQlg8IZ5W0eBq4AHccz/Ssm/D60U2195hUce+DkLFy/nwJ6dXNGpubDZ4/lDmhONR0pO05MCV7BpX4Q9QYRSleCyqwos6SwRiwbs6wvz9R8n+fWmkDBCNuGIfcb+30mGcuqR97O1fQ1TYhgmhwb44uadzheckGRhR5maRJmVi2a4/pK9zG26j2mvj75hyfqGJ2iL+xBSlbClX19LsunIOjYOXImvzKPbM4AaAn01prmSuc0PMznjMjA4ztz2xdyx2ucPOiapr1EcmljEM93XMp5vONa8rDxkZaW6xC9wqnezRcdY+a4S71uXoa3Fw7QUT2+O8cUf1PLCdluEohFCYfuchE3znF0DkJZJvDpG32hJfPYfYeOOmL7rgymWL87TXFvgrt8p8PFbf8AzW37IwzuSbDkYY6FVoFYGLKhzqUuq0xz8xLeodTW+/yF+evM3abO388u9aVYm7ueS1Xms9FFzCYmTCmuYxjS7WbP0N1yx6ucsn9/LvC6T69omkBJCIU3PkRDffyjJvz9uCdc3iVaF0dJAnaN8IN7O58qkALfoMjtd0nU1iI++v6z/4P2zzJ9XArcinRQ9yd4Jh4O9YYYHwkSUR2O+gJs2eejAh3is+04Cbx7yhG+OCFmpyx6942ZuWPgYqixIZQ16Z208JSh4gq1TK/n3ntuxEkUuWvEMS+Zu5cLFGVYs0CTiEHjg+WBHYWTY4qePV/PDR0Oif1jo6hpHhKMO/luUDsRv8003U2rymRLpWVcvnIe4Zq2nr3tXgcuW5IkkAip0RiCFYqpgMDATYnTSwlRlpFdmOhejVHJOUhdLnkUsWiZiadK5SpvbtPTRVpcmnghY1F6ko94jFtNIU+GXBb4v0Bb4RcErB+I89VKCZ7da7OwWRMNSVNeH8YKzf1HsHQPpZLBcMmlXRyKIi5f4esl8nzUri6yaW6I2qXDCCtPUmKbGAKShkYYGJVDByW6Xz1dizeujBFJWusvS0CgtKj1PvwKMWxKksiZ7+sK8ti9K9wC8vMcQ07OmjkaESFZHKL9NcM4rSMeyoCFQnst0ysN3la5KINqbAt3eqGiqDaiv8Wit92mqDYg6PvGIoqkuQAiNe5Z5Rss8OmQxY5LOSQplk7Fpg6EJk8kZi7Fpg4kZk54hKTI5Q2utaKi3hLTsk+SO36oZ9k58QlEIgSVB+ZVvppWKAVCZWXRCAfFoQNiufHDu5ncX9EdvmSVsBrhlQRBUpGAhIBSqjD7//Ok4P3syTtETIggk2bxBriDx/Mqn30IOIhG3kKaJpziuJJyv53knvzN5YqA3hUAKQRAEeJ6PH4BbVqDKfPiGov7UhzI017rkcpVWezisyZUNfvJwhO/+IilKnkHIMbAtiWWZGIaB0hpfvz70oN+x/Z8TT/ptLw0EGnytKzPhhoE0DZywie8Jtuw2vzAyZtA+R9HR4mOHNH0jDt/8aZIf/zoqtHRIVIeQlgmGgULga02geQeheRs86R0ZTNAQTYQwLCGe3KIZnjT1X38iTTis+ce7E2zcGSYctYkmzHOed3wnrv8n7nYufV7l+5TzPi21WZyQ1t0DMeHEbMyQ+f99f/8Xl+SHoWf2ut4AAAAASUVORK5CYII=",
    "as trippy": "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",
    "predator fc": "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",
    "w lotito": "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",
}

def _get_team_logo_html(team_name: str) -> str:
    """Restituisce il tag <img> con il logo della squadra se presente."""
    norm = re.sub(r"[.'\-]", "", str(team_name or "")).strip().lower()
    norm = re.sub(r"\s+", " ", norm)
    b64 = TEAM_LOGOS_B64.get(norm)
    if not b64:
        for k, v in TEAM_LOGOS_B64.items():
            if k in norm or norm in k:
                b64 = v
                break
    if not b64:
        return ""
    alt = html.escape(str(team_name))
    return f'<img class="fc-team-logo" src="data:image/png;base64,{b64}" alt="{alt}" />'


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

    h_logo = _get_team_logo_html(res["home_name"])
    a_logo = _get_team_logo_html(res["away_name"])

    return _compact_html(f"""
    <div class="fc-match-card">
        <div class="fc-match-grid">
            <div class="fc-team-home">
                {h_logo}
                <div class="fc-team-info">
                    <div class="fc-team-name">{h_name}</div>
                    <div class="fc-team-pts">🏠 {h_tot} pt</div>
                </div>
            </div>
            <div class="fc-score-box">
                <div class="fc-score-pill">{g_h} - {g_a}</div>
                <div class="fc-rule-tag">{rule}</div>
            </div>
            <div class="fc-team-away">
                <div class="fc-team-info">
                    <div class="fc-team-name">{a_name}</div>
                    <div class="fc-team-pts">✈️ {a_tot} pt</div>
                </div>
                {a_logo}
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
