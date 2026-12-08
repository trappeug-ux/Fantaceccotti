"""
Web App Streamlit - Calcolatore Automatico FantaCeccotti 2026/2027
Supporta:
  1. Caricamento diretto del PDF delle formazioni da fmsReVo (tutte le partite, senza API key)
  2. Caricamento da screenshot (con Gemini API Key)
  3. Diretta Giornata live con distinzione automatica tra squadre gia' scese in campo e da giocare
Avvio: python -m streamlit run app.py
"""
from datetime import datetime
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

st.set_page_config(page_title="FantaCeccotti Calculator", page_icon="⚽", layout="wide")
st.title("⚽ Calcolatore Automatico FantaCeccotti 2026/2027")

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
    # Rimuove eventuali colonne di voti residue a fine riga se presenti
    name = re.split(r"\s{2,}|\s+\d+(?:[.,]\d+)?\b", name)[0].strip()
    # Mantiene al massimo la prima iniziale senza punto (es. 'Akanji M. O.' -> 'Akanji M')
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
    # Ruolo (P|D|C|A) con eventuale asterisco (es. C*), sigla squadra (2-4 lettere), nome giocatore
    player_re = re.compile(r"^\s*([PDCA])\*?\s+([A-Z]{2,4})\s+(.+?)\s*$")

    for page_idx, page in enumerate(reader.pages):
        text = page.extract_text(extraction_mode="layout") or ""
        lines = text.splitlines()

        # Individua la colonna di separazione tra squadra di casa (sinistra) e trasferta (destra)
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
    st.header("1. Carica Formazioni")

    tab_pdf, tab_screen = st.tabs(["📄 Da PDF (fmsReVo)", "🖼️ Da Screenshot"])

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
                "Scegli la partita da calcolare",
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
    st.header("2. Carica Voti Fantapiu3")

    tab_url, tab_file, tab_paste = st.tabs(["Da URL", "File HTML/CSV", "Incolla testo"])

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
    st.header("3. Opzioni")
    campo_neutro = st.checkbox("Campo neutro (senza +2 casa)", value=False)
    default_six = st.checkbox("6 d'ufficio ai giocatori non trovati (live)", value=False)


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
    """Restituisce le sigle delle squadre di Serie A che hanno gia' almeno un voto (o S.V.)."""
    played_teams = set()
    if not votes_db:
        return played_teams
    for m in pdf_matches:
        for group_key in ("home_starters", "home_bench", "away_starters", "away_bench"):
            for p in m.get(group_key, []):
                team = (p.get("team") or "").strip().upper()
                if not team or team in played_teams:
                    continue
                lookup_name = _resolve_vote_lookup_name(p["name"])
                perf = match_player_vote(lookup_name, p["role"], votes_db, default_six_if_missing=False)
                if perf.voto is not None or perf.sv:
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


def active_players_to_df(players):
    rows = []
    for p in players:
        if p.is_riserva_ufficio or p.is_mancante:
            bm_str = "-"
            voto_str = "-"
        else:
            diff = round(p.totale - p.voto_puro, 2)
            bm_str = f"{diff:+.1f}" if diff != 0 else "-"
            voto_str = f"{p.voto_puro:.1f}"
        rows.append({
            "Ruolo": p.role,
            "Giocatore": p.name,
            "Voto": voto_str,
            "Bonus/Malus": bm_str,
            "Totale": f"{p.totale:.1f}",
            "Note": p.note if p.note else "",
        })
    return pd.DataFrame(rows)


def _count_played(players_list, votes_db):
    """Conta quanti titolari hanno gia' un voto reale (o S.V.) su Fantapiu3."""
    df_real = build_editor_df(players_list, votes_db, False)
    played = 0
    for _, r in df_real.iterrows():
        if not pd.isna(r["Voto"]) or bool(r["S.V."]):
            played += 1
    return played


tab_live, tab_detail = st.tabs(["🔴 Diretta Giornata", "🧮 Dettaglio & Modifica Partita"])

with tab_live:
    if not st.session_state.pdf_matches:
        st.info("Carica il PDF delle formazioni dalla barra laterale (icona **>>** in alto a sinistra da telefono) per vedere tutte le partite in diretta.")
    else:
        c_btn, c_opt = st.columns([1, 2])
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
            st.caption(f"Ultimo aggiornamento voti: **{ts}** • Giocatori in archivio: **{len(st.session_state.votes_db)}**")
        else:
            st.warning("Nessun voto ancora caricato. Premi **Aggiorna Voti Live** qui sopra.")

        wa_lines = ["⚽ *DIRETTA FANTACECCOTTI*"]
        if st.session_state.last_live_update:
            wa_lines.append(f"_Aggiornamento ore {st.session_state.last_live_update}_")
        wa_lines.append("")

        played_teams = _get_teams_with_votes(st.session_state.pdf_matches, st.session_state.votes_db)

        for m in st.session_state.pdf_matches:
            df_hs = build_editor_df(m["home_starters"], st.session_state.votes_db, live_six, played_teams=played_teams)
            df_hb = build_editor_df(m["home_bench"], st.session_state.votes_db, False)
            df_as = build_editor_df(m["away_starters"], st.session_state.votes_db, live_six, played_teams=played_teams)
            df_ab = build_editor_df(m["away_bench"], st.session_state.votes_db, False)

            h_team = TeamLineup(m["home_name"], df_to_performances(df_hs), df_to_performances(df_hb))
            a_team = TeamLineup(m["away_name"], df_to_performances(df_as), df_to_performances(df_ab))
            res = calculate_match(h_team, a_team, campo_neutro=campo_neutro)

            h_played = _count_played(m["home_starters"], st.session_state.votes_db)
            a_played = _count_played(m["away_starters"], st.session_state.votes_db)

            wa_lines.append(
                f"• *{res['home_name']}* {res['goals_home']}-{res['goals_away']} *{res['away_name']}* "
                f"({res['home']['totale']:.2f} vs {res['away']['totale']:.2f})"
            )

            with st.container(border=True):
                st.markdown(
                    f"### {res['home_name']}  **{res['goals_home']} - {res['goals_away']}**  {res['away_name']}"
                )
                st.caption(
                    f"🏠 **{res['home']['totale']:.2f}** pt ({h_played}/11 giocati)  •  "
                    f"✈️ **{res['away']['totale']:.2f}** pt ({a_played}/11 giocati)  •  "
                    f"{res['score_note']}"
                )
                with st.expander("📋 Vedi tabellino live"):
                    lc1, lc2 = st.columns(2)
                    with lc1:
                        st.markdown(f"**🏠 {res['home_name']}**")
                        st.dataframe(active_players_to_df(res["home"]["players"]), use_container_width=True, hide_index=True)
                    with lc2:
                        st.markdown(f"**✈️ {res['away_name']}**")
                        st.dataframe(active_players_to_df(res["away"]["players"]), use_container_width=True, hide_index=True)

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

        st.success(
            f"### {res['home_name']}  **{res['goals_home']} - {res['goals_away']}**  {res['away_name']}  "
            f"({res['home']['totale']:.2f} vs {res['away']['totale']:.2f})"
        )
        st.caption(f"Regola applicata: {res['score_note']}")

        st.subheader("📋 Formazioni definitive scese in campo")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st.markdown(f"**🏠 {res['home_name']}**")
            st.dataframe(active_players_to_df(res["home"]["players"]), use_container_width=True, hide_index=True)
        with f_col2:
            st.markdown(f"**✈️ {res['away_name']}**")
            st.dataframe(active_players_to_df(res["away"]["players"]), use_container_width=True, hide_index=True)

        st.subheader("📊 Riepilogo Punteggi e Modificatori")
        summary_df = pd.DataFrame({
            "Voce": [
                "Totale Base",
                "Mod. Portiere",
                "Mod. Difesa (ricevuto dall'avv.)",
                "Mod. Centrocampo",
                "Mod. Attacco",
                "Fattore Campo",
                "TOTALE FINALE",
            ],
            res["home_name"]: [
                f"{res['home']['base']:.2f}",
                f"{res['home']['mod_portiere']:+.2f}",
                f"{res['home']['mod_difesa_ricevuto']:+.2f}",
                f"{res['home']['mod_centrocampo']:+.2f}",
                f"{res['home']['mod_attacco']:+.2f}",
                f"{res['home']['fattore_campo']:+.2f}",
                f"{res['home']['totale']:.2f}",
            ],
            res["away_name"]: [
                f"{res['away']['base']:.2f}",
                f"{res['away']['mod_portiere']:+.2f}",
                f"{res['away']['mod_difesa_ricevuto']:+.2f}",
                f"{res['away']['mod_centrocampo']:+.2f}",
                f"{res['away']['mod_attacco']:+.2f}",
                f"{res['away']['fattore_campo']:+.2f}",
                f"{res['away']['totale']:.2f}",
            ],
        })
        st.table(summary_df)

        c1, c2 = st.columns(2)
        with c1:
            if res["home"]["logs"]:
                st.info("**Sostituzioni Casa:**\n" + "\n".join(f"- {x}" for x in res["home"]["logs"]))
        with c2:
            if res["away"]["logs"]:
                st.info("**Sostituzioni Trasferta:**\n" + "\n".join(f"- {x}" for x in res["away"]["logs"]))
