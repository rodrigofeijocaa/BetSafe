from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

TIMEOUT = 15

ODDS_API_SPORTS = [
    # Ligas principais (Top 6)
    ("soccer_epl", "Premier League"),
    ("soccer_spain_la_liga", "La Liga"),
    ("soccer_italy_serie_a", "Serie A"),
    ("soccer_germany_bundesliga", "Bundesliga"),
    ("soccer_france_ligue_one", "Ligue 1"),
    ("soccer_portugal_primeira_liga", "Primeira Liga"),
    # Taças domésticas com chave válida na The Odds API
    ("soccer_fa_cup", "FA Cup"),
    ("soccer_england_efl_cup", "EFL Cup"),
    ("soccer_spain_copa_del_rey", "Copa del Rey"),
    ("soccer_italy_coppa_italia", "Coppa Italia"),
    ("soccer_germany_dfb_pokal", "DFB-Pokal"),
    ("soccer_france_coupe_de_france", "Coupe de France"),
    # Competições europeias
    ("soccer_uefa_champs_league", "Champions League"),
    ("soccer_uefa_europa_league", "Europa League"),
    ("soccer_uefa_europa_conference_league", "Conference League"),
]


def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(
        r"\b(fc|cf|sc|ac|as|sl|cd|ud|sd|rc|ca|bk|fk|sk|afc|cp|club|de|do|da|sporting|clube|futebol|united|city|athletic|real|inter)\b",
        " ",
        s,
    )
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def _teams_match(a_norm: str, b_norm: str) -> bool:
    if not a_norm or not b_norm:
        return False
    if a_norm == b_norm or a_norm in b_norm or b_norm in a_norm:
        return True
    toks_a = {t for t in a_norm.split() if len(t) > 2}
    toks_b = {t for t in b_norm.split() if len(t) > 2}
    if not toks_a or not toks_b:
        return False
    overlap = toks_a & toks_b
    if len(overlap) >= min(len(toks_a), len(toks_b)):
        return True
    # Permite correspondência se partilharem pelo menos uma palavra principal longa (>= 5 chars)
    return any(len(t) >= 5 for t in overlap)


def _date_window(target_date: str, days_before: int = 1, days_after: int = 1) -> list[str]:
    if not target_date:
        return []
    try:
        base = datetime.strptime(target_date, "%Y-%m-%d").date()
    except ValueError:
        return [target_date]
    return [
        (base + timedelta(days=offset)).strftime("%Y-%m-%d")
        for offset in range(-days_before, days_after + 1)
    ]


def _normalize_competition_label(raw_name: str, country: str = "") -> str:
    norm = normalize_name(raw_name)
    if "taca de portugal" in norm or ("taca" in norm and "portugal" in normalize_name(country)):
        return "Taça de Portugal"
    return raw_name or "Desconhecida"


def _team_logo_url(team_id: int | str | None) -> str | None:
    if not team_id:
        return None
    return f"https://media.api-sports.io/football/teams/{int(team_id)}.png"


def _safe_get(
    url: str,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
) -> tuple[Any | None, str | None]:
    try:
        resp = requests.get(url, headers=headers or {}, params=params or {}, timeout=TIMEOUT)
        if resp.status_code == 200:
            return resp.json(), None
        if resp.status_code == 401:
            return None, "HTTP 401 (Chave inválida ou não autorizada)"
        if resp.status_code == 403:
            return None, "HTTP 403 (Acesso bloqueado no plano atual)"
        if resp.status_code == 404:
            return None, "HTTP 404 (Recurso/competição não encontrada)"
        if resp.status_code == 429:
            return None, "HTTP 429 (Limite de pedidos atingido)"
        return None, f"HTTP {resp.status_code}: {resp.text[:160]}"
    except requests.RequestException as exc:
        return None, f"Erro de rede: {exc}"


def fetch_the_odds_api(
    api_key: str,
    target_date: str,
    sports: list[tuple[str, str]] | None = None,
    allow_upcoming_fallback: bool = True,
) -> tuple[list[dict[str, Any]], list[str]]:
    if not api_key:
        return [], ["THE_ODDS_API_KEY não configurada."]

    selected_sports = sports or ODDS_API_SPORTS
    exact_matches: list[dict[str, Any]] = []
    upcoming_matches: list[dict[str, Any]] = []
    warnings: list[str] = []

    for sport_key, league_label in selected_sports:
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
        params = {
            "apiKey": api_key,
            "regions": "eu",
            "markets": "h2h,totals",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        data, err = _safe_get(url, params=params)
        if err:
            warnings.append(f"The Odds API ({league_label}): {err}")
            if "401" in err or "429" in err:
                break
            continue

        if not isinstance(data, list):
            continue

        for ev in data:
            commence_iso = ev.get("commence_time", "")
            ev_date = commence_iso[:10] if len(commence_iso) >= 10 else ""

            home = (ev.get("home_team") or "").strip()
            away = (ev.get("away_team") or "").strip()
            if not home or not away:
                continue

            h2h_home: list[float] = []
            h2h_draw: list[float] = []
            h2h_away: list[float] = []
            over15: list[float] = []
            under15: list[float] = []
            over25: list[float] = []
            under25: list[float] = []
            bookmakers_used: set[str] = set()

            for bm in ev.get("bookmakers", []) or []:
                bm_name = bm.get("title") or bm.get("key") or "Casa EU"
                for mkt in bm.get("markets", []) or []:
                    mkey = mkt.get("key")
                    if mkey == "h2h":
                        for out in mkt.get("outcomes", []) or []:
                            price = float(out.get("price") or 0)
                            if price <= 1.0:
                                continue
                            name = (out.get("name") or "").strip()
                            if name == home:
                                h2h_home.append(price)
                                bookmakers_used.add(bm_name)
                            elif name == away:
                                h2h_away.append(price)
                                bookmakers_used.add(bm_name)
                            elif name.lower() == "draw":
                                h2h_draw.append(price)
                                bookmakers_used.add(bm_name)
                    elif mkey == "totals":
                        for out in mkt.get("outcomes", []) or []:
                            point = out.get("point")
                            price = float(out.get("price") or 0)
                            if price <= 1.0:
                                continue
                            name = (out.get("name") or "").strip().lower()
                            if point == 1.5:
                                if name == "over":
                                    over15.append(price)
                                elif name == "under":
                                    under15.append(price)
                            elif point == 2.5:
                                if name == "over":
                                    over25.append(price)
                                elif name == "under":
                                    under25.append(price)

            if not (h2h_home and h2h_draw and h2h_away):
                continue

            item = {
                "match_id": f"odds_{ev.get('id')}",
                "match_date": ev_date,
                "commence_time": commence_iso,
                "competition": league_label,
                "home_team": home,
                "away_team": away,
                "home_norm": normalize_name(home),
                "away_norm": normalize_name(away),
                "home_logo": None,
                "away_logo": None,
                "odd_home_avg": round(sum(h2h_home) / len(h2h_home), 3),
                "odd_draw_avg": round(sum(h2h_draw) / len(h2h_draw), 3),
                "odd_away_avg": round(sum(h2h_away) / len(h2h_away), 3),
                "odd_home_best": round(max(h2h_home), 2),
                "odd_draw_best": round(max(h2h_draw), 2),
                "odd_away_best": round(max(h2h_away), 2),
                "odd_over15_best": round(max(over15), 2) if over15 else None,
                "odd_under15_best": round(max(under15), 2) if under15 else None,
                "odd_over25_best": round(max(over25), 2) if over25 else None,
                "odd_under25_best": round(max(under25), 2) if under25 else None,
                "bookmakers_count": len(bookmakers_used),
                "bookmakers_sample": sorted(bookmakers_used)[:4],
                "odds_source": "The Odds API (EU - Ao Vivo)",
                "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "stats_home": None,
                "stats_away": None,
                "stats_source": "Sem estatísticas reais",
                "is_upcoming_fallback": False,
            }

            if not target_date or ev_date == target_date:
                exact_matches.append(item)
            elif ev_date > target_date:
                upcoming_item = dict(item)
                upcoming_item["is_upcoming_fallback"] = True
                upcoming_matches.append(upcoming_item)

    if exact_matches:
        return exact_matches, warnings

    if allow_upcoming_fallback and upcoming_matches:
        upcoming_matches.sort(key=lambda x: x.get("commence_time", ""))
        return upcoming_matches[:12], warnings

    return [], warnings


def fetch_football_data_matches(api_key: str, target_date: str) -> tuple[list[dict[str, Any]], list[str]]:
    if not api_key:
        return [], ["FOOTBALL_DATA_KEY não configurada."]

    dates = _date_window(target_date, days_before=1, days_after=1)
    date_from = dates[0] if dates else target_date
    date_to = dates[-1] if dates else target_date

    url = "https://api.football-data.org/v4/matches"
    headers = {"X-Auth-Token": api_key}
    params = {"dateFrom": date_from, "dateTo": date_to}
    data, err = _safe_get(url, headers=headers, params=params)
    if err:
        return [], [f"Football-Data.org: {err}"]

    out: list[dict[str, Any]] = []
    for m in (data.get("matches") or []) if isinstance(data, dict) else []:
        home = (m.get("homeTeam") or {}).get("name", "")
        away = (m.get("awayTeam") or {}).get("name", "")
        raw_comp = (m.get("competition") or {}).get("name", "Desconhecida")
        comp = _normalize_competition_label(raw_comp)
        if home and away:
            out.append({
                "match_date": (m.get("utcDate") or "")[:10],
                "competition": comp,
                "home_team": home,
                "away_team": away,
                "home_norm": normalize_name(home),
                "away_norm": normalize_name(away),
                "status": m.get("status", ""),
                "source": "Football-Data.org",
            })
    return out, []


def fetch_apifootball_fixtures(api_key: str, target_date: str) -> tuple[list[dict[str, Any]], list[str]]:
    if not api_key:
        return [], ["APIFOOTBALL_KEY não configurada."]

    out: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_ids: set[Any] = set()

    for d in _date_window(target_date, days_before=1, days_after=1):
        url = "https://v3.football.api-sports.io/fixtures"
        headers = {"x-apisports-key": api_key}
        params = {"date": d, "timezone": "Europe/Lisbon"}
        data, err = _safe_get(url, headers=headers, params=params)
        if err:
            if "Free plans do not have access" not in err:
                warnings.append(f"API-Football ({d}): {err}")
            if "401" in err or "429" in err:
                break
            continue

        api_errors = data.get("errors") if isinstance(data, dict) else None
        if isinstance(api_errors, dict) and api_errors:
            msg = str(list(api_errors.values())[0])
            if "Free plans do not have access" not in msg:
                warnings.append(f"API-Football: {msg}")
            continue

        for item in (data.get("response") or []) if isinstance(data, dict) else []:
            fx = item.get("fixture") or {}
            lg = item.get("league") or {}
            teams = item.get("teams") or {}
            home = (teams.get("home") or {}).get("name", "")
            away = (teams.get("away") or {}).get("name", "")
            country = lg.get("country", "")
            comp = _normalize_competition_label(lg.get("name", ""), country)
            fid = fx.get("id")
            home_id = (teams.get("home") or {}).get("id")
            away_id = (teams.get("away") or {}).get("id")
            if home and away and fid not in seen_ids:
                seen_ids.add(fid)
                out.append({
                    "fixture_id": fid,
                    "league_id": lg.get("id"),
                    "season": lg.get("season"),
                    "competition": comp,
                    "country": country,
                    "home_team": home,
                    "away_team": away,
                    "home_id": home_id,
                    "away_id": away_id,
                    "home_logo": _team_logo_url(home_id),
                    "away_logo": _team_logo_url(away_id),
                    "home_norm": normalize_name(home),
                    "away_norm": normalize_name(away),
                    "status": (fx.get("status") or {}).get("short", ""),
                    "source": "API-Football",
                })
    return out, warnings


def _search_apifootball_team_id(
    api_key: str,
    team_name: str,
    team_norm: str,
    cache: dict[str, int | None] | None = None,
) -> int | None:
    if not (api_key and team_name):
        return None
    cache_key = team_norm or team_name.lower()
    if cache is not None and cache_key in cache:
        return cache[cache_key]

    query = team_norm or team_name
    url = "https://v3.football.api-sports.io/teams"
    headers = {"x-apisports-key": api_key}
    params = {"search": query[:30]}
    data, err = _safe_get(url, headers=headers, params=params)
    if err or not isinstance(data, dict):
        if cache is not None:
            cache[cache_key] = None
        return None

    for entry in data.get("response") or []:
        t_info = entry.get("team") or {}
        t_name = t_info.get("name") or ""
        t_id = t_info.get("id")
        if t_id and _teams_match(team_norm, normalize_name(t_name)):
            resolved = int(t_id)
            if cache is not None:
                cache[cache_key] = resolved
            return resolved

    if cache is not None:
        cache[cache_key] = None
    return None


def _find_team_league_and_season(
    api_key: str,
    team_id: int,
    preferred_season: int | None,
    cache: dict[int, tuple[int, int] | None] | None = None,
) -> tuple[int, int] | None:
    if not (api_key and team_id):
        return None
    if cache is not None and team_id in cache:
        return cache[team_id]

    for s in [preferred_season, 2026, 2025]:
        if not s:
            continue
        url = "https://v3.football.api-sports.io/leagues"
        headers = {"x-apisports-key": api_key}
        params = {"team": team_id, "season": s}
        data, err = _safe_get(url, headers=headers, params=params)
        if err or not isinstance(data, dict):
            continue

        entries = data.get("response") or []
        if not entries:
            continue

        # Prefere competição do tipo "League" para obter estatísticas de época consistentes
        league_first = sorted(
            entries,
            key=lambda e: 0 if ((e.get("league") or {}).get("type") or "").lower() == "league" else 1,
        )
        for entry in league_first:
            lg = entry.get("league") or {}
            lid = lg.get("id")
            if lid:
                resolved = (int(lid), int(s))
                if cache is not None:
                    cache[team_id] = resolved
                return resolved

    if cache is not None:
        cache[team_id] = None
    return None


def fetch_apifootball_team_stats(
    api_key: str,
    team_id: int,
    league_id: int,
    season: int,
) -> dict[str, Any] | None:
    if not (api_key and team_id and league_id):
        return None

    seasons_to_try = [s for s in [season, 2026, 2025] if s]
    seen_seasons: set[int] = set()

    for s in seasons_to_try:
        if s in seen_seasons:
            continue
        seen_seasons.add(s)

        url = "https://v3.football.api-sports.io/teams/statistics"
        headers = {"x-apisports-key": api_key}
        params = {"team": team_id, "league": league_id, "season": s}
        data, err = _safe_get(url, headers=headers, params=params)
        if err or not isinstance(data, dict):
            continue

        resp = data.get("response") or {}
        fixtures = (resp.get("fixtures") or {}).get("played") or {}
        goals_for = ((resp.get("goals") or {}).get("for") or {}).get("average") or {}
        goals_ag = ((resp.get("goals") or {}).get("against") or {}).get("average") or {}
        played_total = int(fixtures.get("total") or 0)
        if played_total > 0:
            return {
                "season": s,
                "played": played_total,
                "form": resp.get("form") or "",
                "goals_for_avg": float(goals_for.get("total") or 0),
                "goals_against_avg": float(goals_ag.get("total") or 0),
                "goals_for_home": float(goals_for.get("home") or goals_for.get("total") or 0),
                "goals_against_home": float(goals_ag.get("home") or goals_ag.get("total") or 0),
                "goals_for_away": float(goals_for.get("away") or goals_for.get("total") or 0),
                "goals_against_away": float(goals_ag.get("away") or goals_ag.get("total") or 0),
            }

    return None


def enrich_matches_with_cross_checks(
    odds_matches: list[dict[str, Any]],
    fd_matches: list[dict[str, Any]],
    af_matches: list[dict[str, Any]],
    af_key: str,
    max_stat_lookups: int = 20,
    max_logo_lookups: int = 30,
) -> list[dict[str, Any]]:
    stat_calls = 0
    logo_calls = 0
    team_id_cache: dict[str, int | None] = {}
    league_cache: dict[int, tuple[int, int] | None] = {}

    for m in odds_matches:
        hn, an = m["home_norm"], m["away_norm"]
        m["verified_fd"] = any(
            _teams_match(hn, f["home_norm"]) and _teams_match(an, f["away_norm"])
            for f in fd_matches
        )
        af_match = next(
            (
                f for f in af_matches
                if _teams_match(hn, f["home_norm"]) and _teams_match(an, f["away_norm"])
            ),
            None,
        )
        m["verified_af"] = af_match is not None

        if af_match and af_match.get("competition") == "Taça de Portugal":
            m["competition"] = "Taça de Portugal"

        home_id = af_match.get("home_id") if af_match else None
        away_id = af_match.get("away_id") if af_match else None
        league_id = af_match.get("league_id") if af_match else None
        season = af_match.get("season") if af_match else None

        if af_key:
            if not home_id and logo_calls < max_logo_lookups:
                home_id = _search_apifootball_team_id(af_key, m["home_team"], hn, team_id_cache)
                logo_calls += 1
            if not away_id and logo_calls < max_logo_lookups:
                away_id = _search_apifootball_team_id(af_key, m["away_team"], an, team_id_cache)
                logo_calls += 1

        m["home_logo"] = _team_logo_url(home_id)
        m["away_logo"] = _team_logo_url(away_id)

        if af_key and stat_calls < max_stat_lookups and home_id and away_id:
            h_league, h_season = int(league_id or 0), int(season or 0)
            a_league, a_season = int(league_id or 0), int(season or 0)

            if not h_league:
                found_h = _find_team_league_and_season(af_key, int(home_id), season, league_cache)
                if found_h:
                    h_league, h_season = found_h
            if not a_league:
                found_a = _find_team_league_and_season(af_key, int(away_id), season, league_cache)
                if found_a:
                    a_league, a_season = found_a

            sh = fetch_apifootball_team_stats(af_key, int(home_id), h_league, h_season) if h_league else None
            sa = fetch_apifootball_team_stats(af_key, int(away_id), a_league, a_season) if a_league else None
            stat_calls += 2

            # Se a taça não deu estatísticas para uma das equipas, tenta a liga principal da equipa
            if not sh:
                found_h = _find_team_league_and_season(af_key, int(home_id), season, league_cache)
                if found_h and found_h[0] != h_league:
                    sh = fetch_apifootball_team_stats(af_key, int(home_id), found_h[0], found_h[1])
            if not sa:
                found_a = _find_team_league_and_season(af_key, int(away_id), season, league_cache)
                if found_a and found_a[0] != a_league:
                    sa = fetch_apifootball_team_stats(af_key, int(away_id), found_a[0], found_a[1])

            if sh and sa:
                m["stats_home"] = sh
                m["stats_away"] = sa
                m["stats_source"] = f"API-Football (Época {sh.get('season')})"
                continue

        m["stats_source"] = (
            "Limite de consultas atingido"
            if stat_calls >= max_stat_lookups
            else "Sem estatísticas reais disponíveis nas fontes"
        )

    return odds_matches