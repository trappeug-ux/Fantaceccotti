"""
Motore di calcolo ufficiale - Regolamento FantaCeccotti 2026/2027
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple


@dataclass
class PlayerPerformance:
    name: str
    role: str  # "P", "D", "C", "A"
    team: str = ""
    voto: Optional[float] = None  # None se non ha giocato o S.V.
    sv: bool = False
    minutes_played: int = 0
    gol_fatti: int = 0
    rigori_segnati: int = 0
    rigori_parati: int = 0
    assist: int = 0  # include assist da fermo (ADF)
    autogol: int = 0
    rigori_sbagliati: int = 0
    gol_subiti: int = 0
    ammonito: bool = False
    espulso: bool = False

    def resolve_voto(self) -> Optional[float]:
        """Applica i casi particolari della Regola 13.3 per determinare il voto puro."""
        if self.voto is not None:
            return float(self.voto)
        if not self.sv:
            return None

        # Portiere S.V.
        if self.role == "P":
            if self.gol_subiti > 0 or self.rigori_parati > 0:
                return 6.0
            if self.espulso:
                return 5.0
            if self.ammonito:
                return 5.5
            if self.minutes_played >= 30:
                return 6.0
            return None

        # Calciatore di movimento S.V.
        if self.espulso:
            return 5.0
        if self.gol_fatti > 0 or self.rigori_segnati > 0 or self.rigori_sbagliati > 0 or self.autogol > 0:
            return 6.0
        if self.ammonito:
            return 5.5
        if self.minutes_played >= 30:
            return 6.0
        return None

    def punti_azione(self) -> float:
        punti = 0.0
        punti += self.gol_fatti * 3.0
        punti += self.rigori_segnati * 2.0
        punti += self.rigori_parati * 3.0
        punti += self.assist * 1.0
        punti -= self.autogol * 2.0
        punti -= self.rigori_sbagliati * 3.0
        punti -= self.gol_subiti * 1.0
        if self.ammonito:
            punti -= 0.5
        if self.espulso:
            punti -= 1.0
        return punti

    def totale_calciatore(self) -> Optional[float]:
        v = self.resolve_voto()
        if v is None:
            return None
        return v + self.punti_azione()


@dataclass
class ActivePlayer:
    name: str
    role: str
    voto_puro: float          # Voto usato per i modificatori (5.0 se riserva d'ufficio o mancante)
    totale: float             # Totale-Calciatore usato per il punteggio base
    note: str = ""
    rigori_parati: int = 0
    ha_segnato: bool = False
    is_riserva_ufficio: bool = False
    is_mancante: bool = False


@dataclass
class TeamLineup:
    name: str
    starters: List[PlayerPerformance]  # 11 titolari
    bench: List[PlayerPerformance]     # fino a 7 panchinari in ordine di priorita


def resolve_lineup(lineup: TeamLineup) -> Tuple[List[ActivePlayer], List[str]]:
    """
    Applica Regola 11: massimo 3 sostituzioni per ruolo in ordine di panchina,
    priorita obbligatoria al portiere, riserva d'ufficio (3 P, 4 movimento) solo per 1 assente.
    """
    active: List[ActivePlayer] = []
    used_bench_idx = set()
    subs_used = 0
    riserva_ufficio_usata = False
    logs: List[str] = []

    # Separa portiere e giocatori di movimento per garantire la priorita del portiere
    indexed_starters = list(enumerate(lineup.starters))
    indexed_starters.sort(key=lambda x: 0 if x[1].role == "P" else 1)

    resolved_map: Dict[int, ActivePlayer] = {}

    for idx, p in indexed_starters:
        v = p.resolve_voto()
        if v is not None:
            resolved_map[idx] = ActivePlayer(
                name=p.name,
                role=p.role,
                voto_puro=v,
                totale=v + p.punti_azione(),
                rigori_parati=p.rigori_parati,
                ha_segnato=(p.gol_fatti > 0 or p.rigori_segnati > 0),
            )
            continue

        # Titolare assente o S.V.: cerca riserva dello stesso ruolo se subs_used < 3
        sub_found = None
        if subs_used < 3:
            for b_idx, b in enumerate(lineup.bench):
                if b_idx in used_bench_idx or b.role != p.role:
                    continue
                bv = b.resolve_voto()
                if bv is not None:
                    sub_found = (b_idx, b, bv)
                    break

        if sub_found is not None:
            b_idx, b, bv = sub_found
            used_bench_idx.add(b_idx)
            subs_used += 1
            logs.append(f"Sostituzione ({p.role}): entra {b.name} per {p.name}")
            resolved_map[idx] = ActivePlayer(
                name=b.name,
                role=b.role,
                voto_puro=bv,
                totale=bv + b.punti_azione(),
                note=f"sub. {p.name}",
                rigori_parati=b.rigori_parati,
                ha_segnato=(b.gol_fatti > 0 or b.rigori_segnati > 0),
            )
        else:
            # Nessuna riserva disponibile o limite sostituzioni raggiunto
            if p.role == "P":
                # Il portiere ha sempre diritto alla riserva d'ufficio (3 punti)
                riserva_ufficio_usata = True
                logs.append(f"Riserva d'ufficio portiere (3) per {p.name}")
                resolved_map[idx] = ActivePlayer(
                    name=f"R.U. ({p.name})",
                    role="P",
                    voto_puro=5.0,
                    totale=3.0,
                    note="riserva d'ufficio",
                    is_riserva_ufficio=True,
                )
            elif not riserva_ufficio_usata and subs_used < 3:
                riserva_ufficio_usata = True
                logs.append(f"Riserva d'ufficio movimento (4) per {p.name}")
                resolved_map[idx] = ActivePlayer(
                    name=f"R.U. ({p.name})",
                    role=p.role,
                    voto_puro=5.0,  # Regola modificatori: conta 5
                    totale=4.0,
                    note="riserva d'ufficio",
                    is_riserva_ufficio=True,
                )
            else:
                logs.append(f"Inferiorita numerica (0) per {p.name}")
                resolved_map[idx] = ActivePlayer(
                    name=f"Assente ({p.name})",
                    role=p.role,
                    voto_puro=5.0,  # Regola modificatori: conta 5
                    totale=0.0,
                    note="inferiorita numerica",
                    is_mancante=True,
                )

    active = [resolved_map[i] for i in range(len(lineup.starters))]
    return active, logs


def mod_portiere(players: List[ActivePlayer]) -> float:
    gk = next((p for p in players if p.role == "P"), None)
    if not gk or gk.is_riserva_ufficio or gk.rigori_parati > 0:
        return 0.0
    v = gk.voto_puro
    if v >= 8.0:
        return 2.0
    if v >= 7.5:
        return 1.5
    if v >= 7.0:
        return 1.0
    if v >= 6.5:
        return 0.5
    return 0.0


def mod_difesa_to_opponent(players: List[ActivePlayer]) -> Tuple[float, float]:
    """
    Restituisce (media_difesa, punti_da_sommare_all_avversario).
    Tabella base per difesa a 4; difesa a 3 peggiora di 1 (+1 all'avv.),
    difesa a 5+ migliora di (n-4) (-(n-4) all'avv.).
    """
    defs = [p for p in players if p.role == "D"]
    n = len(defs)
    if n == 0:
        return 0.0, 0.0
    avg = sum(p.voto_puro for p in defs) / n

    if avg < 5.00:
        base = 4.0
    elif avg < 5.25:
        base = 3.0
    elif avg < 5.50:
        base = 2.0
    elif avg < 5.75:
        base = 1.0
    elif avg < 6.00:
        base = 0.0
    elif avg < 6.25:
        base = -1.0
    elif avg < 6.50:
        base = -2.0
    elif avg < 6.75:
        base = -3.0
    elif avg < 7.00:
        base = -4.0
    else:
        base = -5.0

    # Aggiustamento modulo difensivo
    if n == 3:
        adj = 1.0
    elif n > 4:
        adj = -(n - 4)
    else:
        adj = 0.0

    return round(avg, 3), base + adj


def mod_centrocampo(home_players: List[ActivePlayer], away_players: List[ActivePlayer]) -> Tuple[float, float, float, float]:
    """
    Restituisce (somma_casa, somma_trasferta, mod_casa, mod_trasferta).
    """
    hc = [p.voto_puro for p in home_players if p.role == "C"]
    ac = [p.voto_puro for p in away_players if p.role == "C"]

    sum_h = sum(hc)
    sum_a = sum(ac)

    if len(hc) < len(ac):
        sum_h += 5.0 * (len(ac) - len(hc))
    elif len(ac) < len(hc):
        sum_a += 5.0 * (len(hc) - len(ac))

    diff = abs(sum_h - sum_a)
    if diff < 1.0:
        val = 0.0
    elif diff < 2.0:
        val = 0.5
    elif diff < 3.0:
        val = 1.0
    elif diff < 4.0:
        val = 1.5
    elif diff < 5.0:
        val = 2.0
    elif diff < 6.0:
        val = 2.5
    elif diff < 7.0:
        val = 3.0
    elif diff < 8.0:
        val = 3.5
    else:
        val = 4.0

    if sum_h > sum_a:
        return sum_h, sum_a, val, -val
    elif sum_a > sum_h:
        return sum_h, sum_a, -val, val
    return sum_h, sum_a, 0.0, 0.0


def mod_attacco(players: List[ActivePlayer]) -> float:
    bonus = 0.0
    for p in players:
        if p.role != "A" or p.ha_segnato or p.is_riserva_ufficio or p.is_mancante:
            continue
        v = p.voto_puro
        if v >= 8.0:
            bonus += 2.0
        elif v >= 7.5:
            bonus += 1.5
        elif v >= 7.0:
            bonus += 1.0
        elif v >= 6.5:
            bonus += 0.5
    return bonus


def points_to_goals(tot: float) -> int:
    if tot < 66.0:
        return 0
    if tot < 72.0:
        return 1
    if tot < 77.0:
        return 2
    return 3 + int((tot - 77.0) // 4.0)


def convert_match_score(tot_home: float, tot_away: float) -> Tuple[int, int, str]:
    """
    Applica Tabella di Conversione e Integrazioni (Regola 13.7 e 13.8).
    """
    gh = points_to_goals(tot_home)
    ga = points_to_goals(tot_away)
    note = "Conversione standard"

    # Integrazione a & b: scarto < 3 punti tra intervalli diversi
    if gh != ga and abs(tot_home - tot_away) < 3.0:
        if tot_home < 66.0 or tot_away < 66.0:
            gh, ga = 0, 0
            note = "Pareggio 0-0 (scarto < 3 punti con squadra sotto 66)"
        else:
            max_g = max(gh, ga)
            gh, ga = max_g, max_g
            note = f"Gol omaggio pareggio {gh}-{ga} (scarto < 3 punti)"

    # Integrazione c: squadra sotto 59 punti
    if tot_home < 59.0 and tot_away >= 59.0 and (tot_away - tot_home) >= 3.0:
        ga += 1
        note += " | +1 gol omaggio trasferta (casa < 59)"
    elif tot_away < 59.0 and tot_home >= 59.0 and (tot_home - tot_away) >= 3.0:
        gh += 1
        note += " | +1 gol omaggio casa (trasferta < 59)"

    return gh, ga, note


def calculate_match(home: TeamLineup, away: TeamLineup, campo_neutro: bool = False) -> Dict:
    home_active, home_logs = resolve_lineup(home)
    away_active, away_logs = resolve_lineup(away)

    base_h = sum(p.totale for p in home_active)
    base_a = sum(p.totale for p in away_active)

    mp_h = mod_portiere(home_active)
    mp_a = mod_portiere(away_active)

    avg_def_h, mod_def_to_a = mod_difesa_to_opponent(home_active)
    avg_def_a, mod_def_to_h = mod_difesa_to_opponent(away_active)

    sum_c_h, sum_c_a, mc_h, mc_a = mod_centrocampo(home_active, away_active)

    ma_h = mod_attacco(home_active)
    ma_a = mod_attacco(away_active)

    fc_h = 0.0 if campo_neutro else 2.0
    fc_a = 0.0

    tot_h = base_h + mp_h + mod_def_to_h + mc_h + ma_h + fc_h
    tot_a = base_a + mp_a + mod_def_to_a + mc_a + ma_a + fc_a

    gh, ga, score_note = convert_match_score(tot_h, tot_a)

    return {
        "home_name": home.name,
        "away_name": away.name,
        "goals_home": gh,
        "goals_away": ga,
        "score_note": score_note,
        "home": {
            "players": home_active,
            "logs": home_logs,
            "base": base_h,
            "mod_portiere": mp_h,
            "avg_difesa": avg_def_h,
            "mod_difesa_ricevuto": mod_def_to_h,
            "sum_centrocampo": sum_c_h,
            "mod_centrocampo": mc_h,
            "mod_attacco": ma_h,
            "fattore_campo": fc_h,
            "totale": tot_h,
        },
        "away": {
            "players": away_active,
            "logs": away_logs,
            "base": base_a,
            "mod_portiere": mp_a,
            "avg_difesa": avg_def_a,
            "mod_difesa_ricevuto": mod_def_to_a,
            "sum_centrocampo": sum_c_a,
            "mod_centrocampo": mc_a,
            "mod_attacco": ma_a,
            "fattore_campo": fc_a,
            "totale": tot_a,
        },
    }
