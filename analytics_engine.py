from __future__ import annotations

import math
from typing import Any


def remove_margin_1x2(odd_h: float, odd_d: float, odd_a: float) -> dict[str, float]:
    ih = 1.0 / odd_h
    id_ = 1.0 / odd_d
    ia = 1.0 / odd_a
    overround = ih + id_ + ia
    return {
        "prob_home": ih / overround,
        "prob_draw": id_ / overround,
        "prob_away": ia / overround,
        "overround_pct": round((overround - 1.0) * 100.0, 2),
    }


def _double_chance_odd(odd_1: float, odd_2: float) -> float:
    p_comb = (1.0 / odd_1) + (1.0 / odd_2)
    if p_comb <= 0.02:
        return 1.01
    fair_odd = 1.0 / min(p_comb, 0.99)
    return round(max(1.02, fair_odd * 0.96), 2)


def _implied_odd_from_prob(prob: float, margin: float = 0.06) -> float:
    p_clamped = min(0.95, max(0.05, prob))
    return round(max(1.05, (1.0 / p_clamped) * (1.0 - margin)), 2)


def _poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def estimate_poisson_from_real_stats(stats_home: dict[str, Any], stats_away: dict[str, Any]) -> dict[str, float]:
    lam_h = max(0.25, (stats_home["goals_for_home"] + stats_away["goals_against_away"]) / 2.0)
    lam_a = max(0.20, (stats_away["goals_for_away"] + stats_home["goals_against_home"]) / 2.0)

    p_h = p_d = p_a = p_o15 = p_u15 = p_o25 = p_u25 = p_btts_yes = 0.0
    for gh in range(7):
        for ga in range(7):
            p = _poisson_pmf(gh, lam_h) * _poisson_pmf(ga, lam_a)
            if gh > ga:
                p_h += p
            elif gh == ga:
                p_d += p
            else:
                p_a += p

            total_goals = gh + ga
            if total_goals >= 2:
                p_o15 += p
            else:
                p_u15 += p

            if total_goals >= 3:
                p_o25 += p
            else:
                p_u25 += p

            if gh >= 1 and ga >= 1:
                p_btts_yes += p

    return {
        "xg_home": round(lam_h, 2),
        "xg_away": round(lam_a, 2),
        "prob_home": p_h,
        "prob_draw": p_d,
        "prob_away": p_a,
        "prob_over15": p_o15,
        "prob_under15": p_u15,
        "prob_over25": p_o25,
        "prob_under25": p_u25,
        "prob_btts_yes": p_btts_yes,
        "prob_btts_no": max(0.0, 1.0 - p_btts_yes),
    }


def analyze_match(match: dict[str, Any]) -> dict[str, Any]:
    odd_1 = float(match["odd_home_best"])
    odd_x = float(match["odd_draw_best"])
    odd_2 = float(match["odd_away_best"])

    novig = remove_margin_1x2(
        float(match["odd_home_avg"]),
        float(match["odd_draw_avg"]),
        float(match["odd_away_avg"]),
    )

    p_h_mkt = novig["prob_home"]
    p_d_mkt = novig["prob_draw"]
    p_a_mkt = novig["prob_away"]

    has_stats = bool(match.get("stats_home") and match.get("stats_away"))
    pois = estimate_poisson_from_real_stats(match["stats_home"], match["stats_away"]) if has_stats else None

    p_h = pois["prob_home"] if pois else p_h_mkt
    p_d = pois["prob_draw"] if pois else p_d_mkt
    p_a = pois["prob_away"] if pois else p_a_mkt

    if pois:
        p_o15 = pois["prob_over15"]
        p_u15 = pois["prob_under15"]
        p_o25 = pois["prob_over25"]
        p_u25 = pois["prob_under25"]
        p_btts_yes = pois["prob_btts_yes"]
        p_btts_no = pois["prob_btts_no"]
    else:
        base_o25 = (1.0 / float(match["odd_over25_best"])) if match.get("odd_over25_best") else min(0.75, max(0.35, 1.0 - p_d * 0.6))
        p_o25 = min(0.85, max(0.20, base_o25))
        p_u25 = max(0.15, 1.0 - p_o25)
        p_o15 = min(0.92, max(p_o25 + 0.12, p_o25 * 1.25))
        p_u15 = max(0.08, 1.0 - p_o15)
        p_btts_yes = min(0.82, max(0.25, (p_o25 * 0.85) + (1.0 - abs(p_h - p_a)) * 0.15))
        p_btts_no = max(0.18, 1.0 - p_btts_yes)

    odd_o15 = float(match["odd_over15_best"]) if match.get("odd_over15_best") else _implied_odd_from_prob(p_o15)
    odd_u15 = float(match["odd_under15_best"]) if match.get("odd_under15_best") else _implied_odd_from_prob(p_u15)
    odd_o25 = float(match["odd_over25_best"]) if match.get("odd_over25_best") else _implied_odd_from_prob(p_o25)
    odd_u25 = float(match["odd_under25_best"]) if match.get("odd_under25_best") else _implied_odd_from_prob(p_u25)
    odd_btts_yes = _implied_odd_from_prob(p_btts_yes)
    odd_btts_no = _implied_odd_from_prob(p_btts_no)

    options: list[dict[str, Any]] = [
        {"market": "Casa (1)", "odd": odd_1, "prob": p_h, "mkt_prob": p_h_mkt},
        {"market": "Empate (X)", "odd": odd_x, "prob": p_d, "mkt_prob": p_d_mkt},
        {"market": "Fora (2)", "odd": odd_2, "prob": p_a, "mkt_prob": p_a_mkt},
        {
            "market": "Casa ou Empate (1X)",
            "odd": _double_chance_odd(odd_1, odd_x),
            "prob": min(0.98, p_h + p_d),
            "mkt_prob": min(0.98, p_h_mkt + p_d_mkt),
        },
        {
            "market": "Fora ou Empate (X2)",
            "odd": _double_chance_odd(odd_2, odd_x),
            "prob": min(0.98, p_a + p_d),
            "mkt_prob": min(0.98, p_a_mkt + p_d_mkt),
        },
        {"market": "Mais de 1.5 Golos", "odd": odd_o15, "prob": p_o15, "mkt_prob": 1.0 / odd_o15},
        {"market": "Menos de 1.5 Golos", "odd": odd_u15, "prob": p_u15, "mkt_prob": 1.0 / odd_u15},
        {"market": "Mais de 2.5 Golos", "odd": odd_o25, "prob": p_o25, "mkt_prob": 1.0 / odd_o25},
        {"market": "Menos de 2.5 Golos", "odd": odd_u25, "prob": p_u25, "mkt_prob": 1.0 / odd_u25},
        {"market": "Ambas Marcam (BTTS - Sim)", "odd": odd_btts_yes, "prob": p_btts_yes, "mkt_prob": 1.0 / odd_btts_yes},
        {"market": "Ambas Marcam (BTTS - Não)", "odd": odd_btts_no, "prob": p_btts_no, "mkt_prob": 1.0 / odd_btts_no},
    ]

    for opt in options:
        opt["ev_pct"] = round((opt["prob"] * opt["odd"] - 1.0) * 100.0, 2)
        opt["prob_pct"] = round(opt["prob"] * 100.0, 1)

    playable = [o for o in options if o["odd"] >= 1.15]
    pool = playable if playable else options

    if has_stats:
        pool.sort(key=lambda x: (x["ev_pct"], x["prob"]), reverse=True)
        best = pool[0]
        if best["ev_pct"] >= 2.5 and best["prob_pct"] >= 35.0:
            pick_text = f"{best['market']} @ {best['odd']:.2f} (Prob. {best['prob_pct']}% | EV +{best['ev_pct']}%)"
            ev_val = best["ev_pct"]
        else:
            safer = sorted(
                [o for o in pool if o["prob_pct"] >= 60.0],
                key=lambda x: (x["prob"], x["odd"]),
                reverse=True,
            )
            if safer:
                s_top = safer[0]
                pick_text = f"Alternativa prudente: {s_top['market']} @ {s_top['odd']:.2f} ({s_top['prob_pct']}%)"
                ev_val = s_top["ev_pct"]
            else:
                pick_text = "Sem vantagem clara (Observar)"
                ev_val = best["ev_pct"]
    else:
        top_raw = max(options, key=lambda x: x["prob"])
        if top_raw["odd"] < 1.15:
            alt_pool = [o for o in options if o["odd"] >= 1.15 and o["prob_pct"] >= 55.0]
            if not alt_pool:
                alt_pool = [o for o in options if o["odd"] >= 1.15]
            alt_pool.sort(key=lambda x: (x["prob_pct"] >= 65.0, x["prob"]), reverse=True)
            chosen = alt_pool[0] if alt_pool else top_raw
            pick_text = f"Evita odd <1.15 → {chosen['market']} @ {chosen['odd']:.2f} ({chosen['prob_pct']}%)"
            ev_val = chosen["ev_pct"]
        else:
            solid = [o for o in pool if o["prob_pct"] >= 50.0]
            if solid:
                solid.sort(key=lambda x: (x["prob"], x["odd"]), reverse=True)
                chosen = solid[0]
                pick_text = f"Melhor leitura: {chosen['market']} @ {chosen['odd']:.2f} ({chosen['prob_pct']}%)"
                ev_val = chosen["ev_pct"]
            else:
                pool.sort(key=lambda x: x["prob"], reverse=True)
                chosen = pool[0]
                pick_text = f"Equilibrado → {chosen['market']} @ {chosen['odd']:.2f} ({chosen['prob_pct']}%)"
                ev_val = chosen["ev_pct"]

    return {
        "market_prob_home": round(p_h_mkt * 100, 1),
        "market_prob_draw": round(p_d_mkt * 100, 1),
        "market_prob_away": round(p_a_mkt * 100, 1),
        "overround_pct": novig["overround_pct"],
        "has_real_stats": has_stats,
        "best_value_pick": pick_text,
        "best_value_ev_pct": ev_val,
        "options_evaluated": options,
        "poisson": pois,
    }