"""
Parser voti Gazzetta dello Sport (FSA Milano) da Fantapiu3 (v4 - parser immune a HTML malformato).
Supporta:
1. Download diretto da URL Fantapiu3
2. Pagina HTML salvata dal browser (Ctrl+S)
3. File CSV scaricato dalla sezione Download di Fantapiu3
4. Copia-incolla del testo dalla pagina Fantapiu3
"""
import csv
import io
import os
import re
import unicodedata
from difflib import get_close_matches
from typing import Dict, List, Optional, Tuple
import requests
from rules import PlayerPerformance

FANTAPIU3_URL = "https://fantapiu3.com/voti/voti-gazzetta-sport-fantacalcio-serie-a.php"


def normalize_name(name: str) -> str:
    """Rimuove accenti, punteggiatura, minuti e porta in maiuscolo."""
    name = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    name = name.upper().replace("'", " ").replace(".", " ").replace("-", " ")
    name = re.sub(r"\b\d+\b", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def _strip_tags(html_fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html_fragment)
    return re.sub(r"\s+", " ", text).strip()


def _extract_img_info(cell_html: str) -> List[Tuple[str, str]]:
    """Estrae (nome_file_senza_estensione, title_o_alt_lower) da tutti i tag <img> nella cella."""
    res = []
    for img_tag in re.findall(r"<img\b[^>]*>", cell_html, flags=re.IGNORECASE):
        src_m = re.search(r'src=["\']([^"\']+)["\']', img_tag, flags=re.IGNORECASE)
        if not src_m:
            continue
        src = src_m.group(1)
        fname = os.path.splitext(os.path.basename(src))[0].lower()
        title_m = re.search(r'title=["\']([^"\']*)["\']', img_tag, flags=re.IGNORECASE)
        alt_m = re.search(r'alt=["\']([^"\']*)["\']', img_tag, flags=re.IGNORECASE)
        meta = ((title_m.group(1) if title_m else "") + " " + (alt_m.group(1) if alt_m else "")).lower()
        res.append((fname, meta))
    return res


def _parse_voto_cell(cell_html: str) -> Tuple[Optional[float], bool]:
    """Legge il voto da testo o da immagini Fantapiu3 (v7.png -> 7.0, v65.png -> 6.5, sv.png -> S.V.)."""
    txt = _strip_tags(cell_html).upper().replace(",", ".")
    if txt:
        if "S.V" in txt or txt == "SV":
            return None, True
        try:
            return float(txt), False
        except ValueError:
            pass

    for fname, meta in _extract_img_info(cell_html):
        if fname in ("tr", "blank", "empty"):
            continue
        if "sv" in fname or "s.v" in meta or "senza voto" in meta:
            return None, True
        m = re.match(r"^v(\d+)$", fname)
        if m:
            val = int(m.group(1))
            if val == 10:
                return 10.0, False
            if val > 10:
                return val / 10.0, False
            return float(val), False
        m2 = re.search(r"(\d+)[\._,](\d+)", fname)
        if m2:
            return float(f"{m2.group(1)}.{m2.group(2)}"), False

    return None, False


def _parse_event_cell(cell_html: str, ignore_names=("tr", "gk", "portiere", "imbattuto")) -> int:
    """Conta bonus/malus nella cella ignorando tr.png (vuoto) e gk.png (portiere imbattuto)."""
    txt = _strip_tags(cell_html)
    if txt and txt != "-":
        m = re.search(r"-?\d+", txt)
        if m:
            return abs(int(m.group(0)))

    total = 0
    for fname, meta in _extract_img_info(cell_html):
        if not fname or fname in ignore_names:
            continue
        if "imbattuto" in meta:
            continue
        m = re.search(r"(\d+)", fname)
        if m:
            n = int(m.group(1))
            total += n if n > 0 else 1
        else:
            total += 1
    return total


def parse_fantapiu3_html(html_text: str) -> Dict[str, dict]:
    """Estrae i voti dalle righe <tr>/<td> di Fantapiu3 in modo immune a tag malformati."""
    votes_db: Dict[str, dict] = {}

    for tr_html in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html_text, flags=re.IGNORECASE | re.DOTALL):
        tds = re.findall(r"<td\b[^>]*>(.*?)</td>", tr_html, flags=re.IGNORECASE | re.DOTALL)
        if len(tds) < 6:
            continue

        # Nome giocatore: primo <p> nella prima cella (evita minuti di sostituzione nel secondo <p>)
        p_match = re.search(r"<p\b[^>]*>(.*?)</p>", tds[0], flags=re.IGNORECASE | re.DOTALL)
        raw_name = _strip_tags(p_match.group(1) if p_match else tds[0])
        norm_name = normalize_name(raw_name)
        if not norm_name or norm_name in ("GIOCATORE", "CALCIATORE", "NOME"):
            continue

        voto, sv = _parse_voto_cell(tds[1])
        if voto is None and not sv:
            continue

        # Colonne Fantapiu3:
        # 0:Giocatore, 1:Voto, 2:GS/PI, 3:GF, 4:GSR, 5:AM, 6:ES, 7:RS/RP, 8:AUT, 9:ASS, 10:ADF
        gol_subiti = _parse_event_cell(tds[2]) if len(tds) > 2 else 0
        gf = _parse_event_cell(tds[3]) if len(tds) > 3 else 0
        gsr = _parse_event_cell(tds[4]) if len(tds) > 4 else 0
        am = (_parse_event_cell(tds[5]) > 0) if len(tds) > 5 else False
        es = (_parse_event_cell(tds[6]) > 0) if len(tds) > 6 else False

        rigori_parati = 0
        rigori_sbagliati = 0
        if len(tds) > 7:
            for fname, meta in _extract_img_info(tds[7]):
                if not fname or fname == "tr":
                    continue
                m = re.search(r"(\d+)", fname)
                cnt = int(m.group(1)) if m else 1
                if "parat" in meta or "rp" in fname or "par" in fname:
                    rigori_parati += cnt
                else:
                    rigori_sbagliati += cnt

        aut = _parse_event_cell(tds[8]) if len(tds) > 8 else 0
        ass = _parse_event_cell(tds[9]) if len(tds) > 9 else 0
        adf = _parse_event_cell(tds[10]) if len(tds) > 10 else 0

        votes_db[norm_name] = {
            "raw_name": raw_name,
            "voto": voto,
            "sv": sv,
            "gol_subiti": gol_subiti,
            "gol_fatti": gf,
            "rigori_segnati": gsr,
            "ammonito": am,
            "espulso": es,
            "rigori_parati": rigori_parati,
            "rigori_sbagliati": rigori_sbagliati,
            "autogol": aut,
            "assist": ass + adf,
        }

    return votes_db


def fetch_fantapiu3_votes(url: str = FANTAPIU3_URL) -> Dict[str, dict]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    return parse_fantapiu3_html(resp.text)


def parse_fantapiu3_csv(file_bytes: bytes) -> Dict[str, dict]:
    text = file_bytes.decode("utf-8", errors="replace")
    delimiter = ";" if text.count(";") > text.count(",") else ","
    if text.count("\t") > max(text.count(";"), text.count(",")):
        delimiter = "\t"

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    votes_db: Dict[str, dict] = {}
    header_map = {}

    for row in reader:
        if not row or len(row) < 3:
            continue
        upper_row = [c.strip().upper() for c in row]

        if any(k in upper_row for k in ("NOME", "GIOCATORE", "CALCIATORE")) and any(
            k in upper_row for k in ("VOTO", "V", "FSA", "GAZZETTA")
        ):
            header_map = {col: idx for idx, col in enumerate(upper_row)}
            continue

        def get_col(names, default_idx=None):
            for n in names:
                if n in header_map and header_map[n] < len(row):
                    return row[header_map[n]].strip()
            if default_idx is not None and default_idx < len(row):
                return row[default_idx].strip()
            return ""

        raw_name = get_col(["NOME", "GIOCATORE", "CALCIATORE"], 1 if len(row) > 4 else 0)
        norm_name = normalize_name(raw_name)
        if not norm_name or norm_name in ("NOME", "GIOCATORE", "CALCIATORE"):
            continue

        voto_txt = get_col(["VOTO", "V", "FSA", "GAZZETTA"], 3 if len(row) > 4 else 1).upper().replace(",", ".")
        sv = "S.V" in voto_txt or voto_txt in ("SV", "6*")
        voto = None
        if not sv:
            try:
                voto = float(voto_txt)
            except ValueError:
                continue

        def to_int(val):
            m = re.search(r"\d+", str(val))
            return int(m.group(0)) if m else 0

        gf = to_int(get_col(["GF", "GOL FATTI", "GOL"]))
        gs = to_int(get_col(["GS", "GOL SUBITI"]))
        rp = to_int(get_col(["RP", "RIGORI PARATI"]))
        rs = to_int(get_col(["RS", "RIGORI SBAGLIATI"]))
        gsr = to_int(get_col(["GSR", "RIGORI SEGNATI", "RF"]))
        aut = to_int(get_col(["AUT", "AUTOGOL", "AU"]))
        ass = to_int(get_col(["ASS", "ASSIST"]))
        adf = to_int(get_col(["ADF", "ASSIST DA FERMO", "ASF"]))
        am = to_int(get_col(["AMM", "AM", "AMMONIZIONI"])) > 0
        es = to_int(get_col(["ESP", "ES", "ESPULSIONI"])) > 0

        votes_db[norm_name] = {
            "raw_name": raw_name,
            "voto": voto,
            "sv": sv,
            "gol_subiti": gs,
            "gol_fatti": gf,
            "rigori_segnati": gsr,
            "ammonito": am,
            "espulso": es,
            "rigori_parati": rp,
            "rigori_sbagliati": rs,
            "autogol": aut,
            "assist": ass + adf,
        }

    return votes_db


def parse_pasted_text(pasted: str) -> Dict[str, dict]:
    votes_db: Dict[str, dict] = {}
    for line in pasted.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = re.split(r"\t+|\s{2,}", line)
        if len(parts) < 2:
            m = re.match(r"^([A-Za-z'\-\.\s]+?)\s+(S\.V\.|SV|\d(?:[\.,]5)?)(?:\s|$)", line, re.IGNORECASE)
            if not m:
                continue
            raw_name, voto_txt = m.group(1), m.group(2)
        else:
            raw_name, voto_txt = parts[0], parts[1]

        norm_name = normalize_name(raw_name)
        if not norm_name or norm_name in ("GIOCATORE", "VOTO"):
            continue

        voto_txt = voto_txt.strip().upper().replace(",", ".")
        sv = "S.V" in voto_txt or voto_txt == "SV"
        voto = None
        if not sv:
            try:
                voto = float(voto_txt)
            except ValueError:
                continue

        votes_db[norm_name] = {
            "raw_name": raw_name,
            "voto": voto,
            "sv": sv,
            "gol_subiti": 0,
            "gol_fatti": 0,
            "rigori_segnati": 0,
            "ammonito": False,
            "espulso": False,
            "rigori_parati": 0,
            "rigori_sbagliati": 0,
            "autogol": 0,
            "assist": 0,
        }
    return votes_db


def match_player_vote(
    player_name: str,
    role: str,
    votes_db: Dict[str, dict],
    default_six_if_missing: bool = False,
) -> PlayerPerformance:
    norm = normalize_name(player_name)
    surname = norm.split()[0] if norm else ""

    entry = votes_db.get(norm) or votes_db.get(surname)
    if entry is None and votes_db:
        candidates = [k for k in votes_db.keys() if k.startswith(surname)]
        if len(candidates) == 1:
            entry = votes_db[candidates[0]]
        else:
            close = get_close_matches(norm, list(votes_db.keys()), n=1, cutoff=0.72)
            if not close and surname:
                close = get_close_matches(surname, list(votes_db.keys()), n=1, cutoff=0.78)
            if close:
                entry = votes_db[close[0]]

    if entry is None:
        return PlayerPerformance(
            name=player_name,
            role=role,
            voto=6.0 if default_six_if_missing else None,
            sv=False,
        )

    return PlayerPerformance(
        name=player_name,
        role=role,
        voto=entry["voto"],
        sv=entry["sv"],
        gol_fatti=entry["gol_fatti"],
        rigori_segnati=entry["rigori_segnati"],
        rigori_parati=entry["rigori_parati"],
        assist=entry["assist"],
        autogol=entry["autogol"],
        rigori_sbagliati=entry["rigori_sbagliati"],
        gol_subiti=entry["gol_subiti"],
        ammonito=entry["ammonito"],
        espulso=entry["espulso"],
    )
