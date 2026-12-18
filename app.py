from __future__ import annotations

import base64
import textwrap
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from ai_analyst import analyze_with_gemini_bundle
from analytics_engine import analyze_match
from config import get_all_keys
from data_sources import (
    enrich_matches_with_cross_checks,
    fetch_apifootball_fixtures,
    fetch_football_data_matches,
    fetch_the_odds_api,
)

LISBON_TZ = ZoneInfo("Europe/Lisbon")
MAX_WINDOW_DAYS = 1
BASE_DIR = Path(__file__).resolve().parent
CANDIDATE_LOGOS = [
    BASE_DIR / "assets" / "logo_betsafe.png",
    BASE_DIR / "assets" / "logo_betsafe.webp",
    BASE_DIR / "assets" / "logo_betsafe.jpg",
]

TAB_CARDS = "🃏 Grelha de Jogos"
TAB_DETAIL = "🔍 Análise Detalhada + IA"


def _resolve_logo_path() -> Path | None:
    for path in CANDIDATE_LOGOS:
        if path.exists() and path.stat().st_size > 0:
            return path
    return None


def _logo_data_uri() -> str | None:
    path = _resolve_logo_path()
    if not path:
        return None
    suffix = path.suffix.lower()
    mime = "image/png" if suffix == ".png" else ("image/webp" if suffix == ".webp" else "image/jpeg")
    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


resolved_logo = _resolve_logo_path()

st.set_page_config(
    page_title="Betsafe AI",
    page_icon=str(resolved_logo) if resolved_logo else "⚽",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    textwrap.dedent(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

            html, body, [class*="css"] {
                font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            }
            .stApp {
                background:
                    radial-gradient(ellipse 88% 52% at 8% -8%, rgba(16, 185, 129, 0.34), transparent 58%),
                    radial-gradient(ellipse 78% 48% at 92% -4%, rgba(56, 189, 248, 0.30), transparent 56%),
                    radial-gradient(ellipse 68% 46% at 78% 58%, rgba(244, 63, 94, 0.16), transparent 60%),
                    radial-gradient(ellipse 72% 52% at 20% 96%, rgba(168, 85, 247, 0.22), transparent 62%),
                    linear-gradient(180deg, #090d1b 0%, #050814 100%);
                color: #f8fafc;
            }
            .block-container {
                padding-top: 1.25rem;
                padding-bottom: 3rem;
                max-width: 1320px;
            }
            .mono {
                font-family: 'JetBrains Mono', monospace;
                font-variant-numeric: tabular-nums;
            }

            @keyframes fadeSlideUp {
                from { opacity: 0; transform: translateY(10px); }
                to { opacity: 1; transform: translateY(0); }
            }
            @keyframes pulseGlow {
                0%, 100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.72); transform: scale(1); }
                50% { box-shadow: 0 0 0 8px rgba(52, 211, 153, 0); transform: scale(1.06); }
            }
            @keyframes shimmerSweep {
                0% { transform: translateX(-120%); }
                100% { transform: translateX(260%); }
            }
            @keyframes barFill {
                from { transform: scaleX(0); transform-origin: left; }
                to { transform: scaleX(1); transform-origin: left; }
            }

            .sidebar-cue {
                position: fixed;
                top: 0.72rem;
                left: 3.6rem;
                z-index: 999990;
                display: inline-flex;
                align-items: center;
                gap: 0.45rem;
                padding: 0.42rem 0.88rem;
                border-radius: 999px;
                background: linear-gradient(90deg, rgba(16, 185, 129, 0.96), rgba(56, 189, 248, 0.96));
                color: #050814;
                font-size: 0.76rem;
                font-weight: 800;
                letter-spacing: 0.03em;
                box-shadow: 0 10px 28px rgba(16, 185, 129, 0.35);
                animation: pulseGlow 2s ease-in-out infinite;
                pointer-events: none;
            }

            .hero-shell {
                position: relative;
                overflow: hidden;
                background: linear-gradient(125deg, rgba(16, 185, 129, 0.24), rgba(14, 165, 233, 0.18) 48%, rgba(168, 85, 247, 0.22) 100%);
                border: 1px solid rgba(125, 211, 252, 0.36);
                border-radius: 26px;
                padding: 1.55rem 1.8rem;
                margin-bottom: 1.15rem;
                box-shadow: 0 24px 60px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.14);
                animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
            }
            .hero-shell::after {
                content: "";
                position: absolute;
                inset: 0;
                width: 45%;
                background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.08), transparent);
                animation: shimmerSweep 6.2s ease-in-out infinite;
                pointer-events: none;
            }
            .hero-row {
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 0.9rem;
                position: relative;
                z-index: 1;
            }
            .brand-wrap {
                display: flex;
                align-items: center;
                gap: 1rem;
            }
            .brand-logo {
                width: 74px;
                height: 74px;
                object-fit: contain;
                border-radius: 18px;
                background: rgba(255, 255, 255, 0.06);
                padding: 4px;
                border: 1px solid rgba(125, 211, 252, 0.38);
                box-shadow: 0 8px 24px rgba(0, 0, 0, 0.32);
            }
            .brand-title {
                margin: 0;
                font-size: 2.15rem;
                font-weight: 800;
                letter-spacing: -0.035em;
                background: linear-gradient(95deg, #ffffff 0%, #6ee7b7 35%, #38bdf8 70%, #f472b6 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            .hero-sub {
                margin: 0.32rem 0 0 0;
                color: #cbd5e1;
                font-size: 0.92rem;
            }
            .pill-group {
                display: flex;
                align-items: center;
                gap: 0.45rem;
                flex-wrap: wrap;
            }
            .live-pill {
                display: inline-flex;
                align-items: center;
                gap: 0.46rem;
                background: rgba(16, 185, 129, 0.22);
                border: 1px solid rgba(52, 211, 153, 0.56);
                color: #a7f3d0;
                padding: 0.35rem 0.85rem;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 700;
            }
            .live-dot {
                width: 8px;
                height: 8px;
                border-radius: 999px;
                background: #34d399;
                animation: pulseGlow 2.1s ease-in-out infinite;
            }
            .win-pill {
                background: rgba(30, 41, 59, 0.88);
                border: 1px solid rgba(192, 132, 252, 0.40);
                color: #f3e8ff;
                padding: 0.35rem 0.85rem;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 600;
            }
            .top-pick-card {
                background: linear-gradient(145deg, rgba(245, 158, 11, 0.20), rgba(16, 185, 129, 0.16) 55%, rgba(15, 23, 42, 0.94));
                border: 1px solid rgba(251, 191, 36, 0.46);
                border-radius: 20px;
                padding: 1rem 1.15rem;
                margin-bottom: 0.42rem;
                transition: transform 0.22s ease, border-color 0.22s ease;
                animation: fadeSlideUp 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
            }
            .top-pick-card:hover {
                transform: translateY(-3px);
                border-color: rgba(253, 224, 71, 0.88);
            }
            .tp-rank {
                font-size: 0.72rem;
                font-weight: 800;
                letter-spacing: 0.08em;
                color: #fde047;
                text-transform: uppercase;
            }
            .tp-teams {
                font-size: 1rem;
                font-weight: 800;
                color: #ffffff;
                margin: 0.28rem 0;
            }
            .tp-pick {
                font-size: 0.82rem;
                color: #6ee7b7;
                font-weight: 700;
            }
            .kpi-grid-card {
                border-radius: 18px;
                padding: 1rem 1.2rem;
                transition: transform 0.2s ease;
            }
            .kpi-grid-card:hover { transform: translateY(-2px); }
            .kpi-cyan { background: linear-gradient(155deg, rgba(14, 165, 233, 0.22), rgba(10, 16, 32, 0.94)); border: 1px solid rgba(56, 189, 248, 0.38); }
            .kpi-violet { background: linear-gradient(155deg, rgba(168, 85, 247, 0.22), rgba(10, 16, 32, 0.94)); border: 1px solid rgba(192, 132, 252, 0.38); }
            .kpi-amber { background: linear-gradient(155deg, rgba(245, 158, 11, 0.22), rgba(10, 16, 32, 0.94)); border: 1px solid rgba(251, 191, 36, 0.38); }
            .kpi-emerald { background: linear-gradient(155deg, rgba(16, 185, 129, 0.24), rgba(10, 16, 32, 0.94)); border: 1px solid rgba(52, 211, 153, 0.42); }
            .kpi-top { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #cbd5e1; }
            .kpi-val { font-size: 1.65rem; font-weight: 800; color: #ffffff; margin-top: 0.22rem; }
            .kpi-hint { font-size: 0.76rem; color: #94a3b8; margin-top: 0.14rem; }

            .match-card {
                position: relative;
                background: linear-gradient(165deg, rgba(20, 31, 56, 0.94), rgba(11, 16, 30, 0.98));
                border: 1px solid rgba(99, 102, 241, 0.28);
                border-radius: 22px;
                padding: 1.15rem 1.28rem 1.02rem 1.28rem;
                margin-bottom: 0.45rem;
                transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
                animation: fadeSlideUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
            }
            .match-card:hover {
                transform: translateY(-3px);
                border-color: rgba(56, 189, 248, 0.72);
                box-shadow: 0 18px 38px rgba(14, 165, 233, 0.16);
            }
            .match-card.is-value {
                background: linear-gradient(165deg, rgba(16, 185, 129, 0.18), rgba(14, 165, 233, 0.09) 55%, rgba(10, 15, 28, 0.98));
                border-color: rgba(52, 211, 153, 0.55);
            }
            .mc-top { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; margin-bottom: 0.65rem; font-size: 0.78rem; color: #cbd5e1; }
            .mc-comp { background: linear-gradient(90deg, rgba(56, 189, 248, 0.24), rgba(168, 85, 247, 0.22)); color: #e0f2fe; border: 1px solid rgba(125, 211, 252, 0.42); padding: 0.18rem 0.65rem; border-radius: 999px; font-weight: 700; }
            .mc-score { background: rgba(168, 85, 247, 0.25); color: #f3e8ff; border: 1px solid rgba(192, 132, 252, 0.48); padding: 0.16rem 0.58rem; border-radius: 999px; font-size: 0.7rem; font-weight: 700; }
            .mc-tag-ev { background: rgba(16, 185, 129, 0.24); color: #a7f3d0; border: 1px solid rgba(52, 211, 153, 0.52); padding: 0.16rem 0.58rem; border-radius: 999px; font-size: 0.7rem; font-weight: 700; }
            .mc-tag-ai { background: rgba(244, 63, 94, 0.22); color: #ffe4e6; border: 1px solid rgba(251, 113, 133, 0.48); padding: 0.16rem 0.58rem; border-radius: 999px; font-size: 0.7rem; font-weight: 700; }
            .mc-teams { display: flex; align-items: center; gap: 0.52rem; flex-wrap: wrap; font-size: 1.09rem; font-weight: 800; color: #ffffff; margin-bottom: 0.72rem; }
            .mc-vs { color: #f472b6; font-weight: 700; font-size: 0.82rem; text-transform: uppercase; }
            .team-crest { object-fit: contain; vertical-align: middle; border-radius: 7px; background: rgba(255, 255, 255, 0.08); padding: 2px; }
            .prob-bar { display: flex; height: 8px; width: 100%; border-radius: 999px; overflow: hidden; background: rgba(30, 41, 59, 0.9); margin-bottom: 0.58rem; gap: 2px; animation: barFill 0.65s ease-out both; }
            .prob-h { background: linear-gradient(90deg, #10b981, #34d399); }
            .prob-d { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
            .prob-a { background: linear-gradient(90deg, #0284c7, #38bdf8); }
            .edge-meter { height: 5px; width: 100%; border-radius: 999px; background: rgba(30, 41, 59, 0.85); overflow: hidden; margin-bottom: 0.72rem; }
            .edge-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #38bdf8, #a855f7, #f43f5e, #34d399); animation: barFill 0.75s ease-out both; }
            .mc-odds-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.45rem; margin-bottom: 0.7rem; }
            .odd-box { background: rgba(15, 23, 42, 0.92); border: 1px solid rgba(148, 163, 184, 0.22); border-radius: 12px; padding: 0.44rem 0.58rem; display: flex; align-items: center; justify-content: space-between; font-size: 0.84rem; }
            .odd-lbl { color: #94a3b8; font-size: 0.72rem; font-weight: 700; }
            .odd-val { color: #ffffff; font-weight: 700; font-family: 'JetBrains Mono', monospace; }
            .mc-goal { font-size: 0.8rem; color: #e2e8f0; margin-bottom: 0.62rem; display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; flex-wrap: wrap; }
            .mc-pick { background: linear-gradient(90deg, rgba(16, 185, 129, 0.24), rgba(56, 189, 248, 0.16)); border: 1px solid rgba(52, 211, 153, 0.48); color: #d1fae5; border-radius: 14px; padding: 0.56rem 0.82rem; font-size: 0.84rem; font-weight: 700; line-height: 1.35; }
            .detail-banner { background: linear-gradient(130deg, rgba(16, 185, 129, 0.20), rgba(56, 189, 248, 0.14) 50%, rgba(168, 85, 247, 0.18) 100%); border: 1px solid rgba(125, 211, 252, 0.34); border-radius: 24px; padding: 1.35rem 1.55rem; margin-bottom: 1rem; animation: fadeSlideUp 0.4s cubic-bezier(0.22, 1, 0.36, 1) both; }
            .detail-header { display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap; font-size: 1.6rem; font-weight: 800; margin-bottom: 0.35rem; }
            .detail-pick { background: rgba(16, 185, 129, 0.22); border: 1px solid rgba(52, 211, 153, 0.52); border-left: 5px solid #34d399; border-radius: 15px; padding: 0.95rem 1.2rem; margin: 0.75rem 0 1.1rem 0; color: #ecfdf5; font-weight: 700; }
            .sim-card { background: linear-gradient(180deg, rgba(17, 25, 46, 0.92), rgba(9, 13, 25, 0.96)); border: 1px solid rgba(168, 85, 247, 0.28); border-radius: 20px; padding: 1.05rem 1.25rem; margin-bottom: 1rem; animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both; }
        </style>
        """
    ),
    unsafe_allow_html=True,
)

keys = get_all_keys()
now_lisbon = datetime.now(LISBON_TZ)
today_str = now_lisbon.strftime("%Y-%m-%d")
horizon_end_str = (now_lisbon + timedelta(days=MAX_WINDOW_DAYS)).strftime("%Y-%m-%d")

for key, default in (
    ("active_view", TAB_CARDS),
    ("selected_match_id", None),
    ("ai_bundles", {}),
    ("quick_filter", "Todos"),
    ("favorites", set()),
    ("slip", []),
    ("prev_slip_count", 0),
):
    if key not in st.session_state:
        st.session_state[key] = default


def _edge_score(an: dict) -> int:
    score = 52.0
    ev = float(an.get("best_value_ev_pct") or 0.0)
    score += max(-15.0, min(32.0, ev * 3.2))
    overround = float(an.get("overround_pct") or 6.0)
    score += max(-10.0, min(12.0, (7.0 - overround) * 2.5))
    return int(round(max(18, min(99, score))))


def _recommended_option(an: dict) -> dict:
    playable = [o for o in (an.get("options_evaluated") or []) if float(o.get("odd") or 0.0) >= 1.15]
    if not playable:
        return {"market": "Mercado Indisponível", "odd": 1.0, "prob": 0.0, "prob_pct": 0.0, "ev_pct": 0.0}
    raw_pick = str(an.get("best_value_pick") or "").lower()
    for opt in playable:
        m_low = str(opt.get("market") or "").lower()
        odd_val = float(opt.get("odd") or 0.0)
        if (m_low and m_low in raw_pick) or f"@{odd_val:.2f}" in raw_pick:
            return opt
    return max(playable, key=lambda o: (float(o.get("ev_pct") or -999.0), float(o.get("prob") or 0.0)))


def _odds_signature(m: dict) -> str:
    return f"{m.get('odd_home_best')}:{m.get('odd_draw_best')}:{m.get('odd_away_best')}"


def _active_ai_bundle(mid: str, m: dict) -> dict | None:
    bundle = st.session_state["ai_bundles"].get(mid)
    if isinstance(bundle, dict) and bundle.get("odds_sig") == _odds_signature(m):
        return bundle
    return None


def _pick_for_slip(mid: str, m: dict, an: dict) -> tuple[dict, str]:
    bundle = _active_ai_bundle(mid, m)
    if bundle and isinstance(bundle.get("pick"), dict) and float(bundle["pick"].get("odd") or 0.0) >= 1.15:
        return bundle["pick"], "IA Gemini"
    return _recommended_option(an), "Motor"


def _clean_pick_badge(raw_pick: str) -> str:
    text = raw_pick or ""
    for prefix in ("Evita odd <1.15 → ", "Melhor leitura: ", "Equilibrado → ", "Alternativa prudente: "):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    return text


def _logo_img(url: str | None, size: int = 26) -> str:
    if not url:
        return ""
    return (
        f'<img src="{url}" alt="" width="{size}" height="{size}" '
        f'class="team-crest" onerror="this.style.display=\'none\'" />'
    )


def _top_goal_option(an: dict) -> dict | None:
    goal_opts = [
        o for o in (an.get("options_evaluated") or [])
        if ("Golos" in o["market"] or "BTTS" in o["market"]) and float(o.get("odd") or 0.0) >= 1.15
    ]
    goal_opts.sort(key=lambda x: float(x.get("prob") or 0.0), reverse=True)
    return goal_opts[0] if goal_opts else None


def _add_to_slip(m: dict, market: str, odd: float, prob_pct: float, source: str) -> None:
    mid = m["match_id"]
    st.session_state["slip"] = [s for s in st.session_state["slip"] if s["match_id"] != mid]
    st.session_state["slip"].append({
        "match_id": mid,
        "match": f"{m['home_team']} vs {m['away_team']}",
        "competition": m["competition"],
        "market": market,
        "odd": float(odd),
        "prob": float(prob_pct) / 100.0,
        "source": source,
    })


@st.cache_data(ttl=1800, show_spinner=False)
def load_upcoming_window_data(start_date: str, end_date: str) -> tuple[list[dict], list[str]]:
    warnings: list[str] = []
    odds_matches, w_odds = fetch_the_odds_api(
        keys["THE_ODDS_API_KEY"],
        target_date="",
        allow_upcoming_fallback=True,
    )
    warnings.extend(w_odds)

    filtered_window = [
        m for m in odds_matches
        if not m.get("match_date") or (start_date <= m["match_date"] <= end_date)
    ]
    # Se a janela curta vier vazia mas a API devolveu jogos, mantém os jogos disponíveis
    matches_to_use = filtered_window if filtered_window else odds_matches

    fd_matches, w_fd = fetch_football_data_matches(keys["FOOTBALL_DATA_KEY"], start_date)
    warnings.extend(w_fd)

    af_matches, w_af = fetch_apifootball_fixtures(keys["APIFOOTBALL_KEY"], start_date)
    warnings.extend(w_af)

    if matches_to_use:
        matches_to_use = enrich_matches_with_cross_checks(
            matches_to_use,
            fd_matches,
            af_matches,
            af_key=keys["APIFOOTBALL_KEY"],
            max_stat_lookups=0,
            max_logo_lookups=30,
        )
        matches_to_use.sort(key=lambda x: x.get("commence_time", ""))

    return matches_to_use, warnings


@st.cache_data(ttl=3600, show_spinner=False)
def get_cached_gemini_bundle(match_id: str, odds_sig: str, match: dict, analysis: dict) -> dict:
    bundle = analyze_with_gemini_bundle(match, analysis, keys.get("GEMINI_API_KEY", ""))
    return {**bundle, "odds_sig": odds_sig}


slip_count = len(st.session_state["slip"])
prev_slip_count = st.session_state.get("prev_slip_count", 0)
if slip_count >= 2 and prev_slip_count < 2:
    st.toast("VERIFICA AQUI O TEU BILHETE", icon="⚡")
st.session_state["prev_slip_count"] = slip_count

if slip_count >= 2:
    st.markdown(
        '<div class="sidebar-cue">← VERIFICA AQUI O TEU BILHETE</div>',
        unsafe_allow_html=True,
    )

# Sidebar pública: Logo + Bilhete Inteligente
with st.sidebar:
    if resolved_logo:
        st.image(str(resolved_logo), width=120)
    st.markdown(f"### ⚡ Bilhete Inteligente ({slip_count})")
    if st.session_state["slip"]:
        total_odd = 1.0
        joint_prob = 1.0
        for item in st.session_state["slip"]:
            total_odd *= float(item["odd"])
            joint_prob *= float(item["prob"])
            src_tag = f" • *{item.get('source', 'Motor')}*"
            st.markdown(f"**{item['match']}**\n\n{item['market']} @ `{item['odd']:.2f}`{src_tag}")
            if st.button("Remover", key=f"rm_{item['match_id']}"):
                st.session_state["slip"] = [s for s in st.session_state["slip"] if s["match_id"] != item["match_id"]]
                st.rerun()
            st.markdown("---")
        slip_stake = st.number_input("Stake do bilhete (€)", min_value=1.0, max_value=1000.0, value=10.0, step=1.0)
        st.metric("Odd Total", f"{total_odd:.2f}")
        st.metric("Retorno Potencial", f"{slip_stake * total_odd:.2f} €")
        st.caption(f"Probabilidade conjunta estimada: **{joint_prob * 100:.1f}%**")

        summary_lines = ["Betsafe AI — Bilhete:"]
        for it in st.session_state["slip"]:
            summary_lines.append(f"- {it['match']}: {it['market']} @ {it['odd']:.2f}")
        summary_lines.append(f"Odd Total: {total_odd:.2f} | Stake: {slip_stake:.2f}€ | Retorno: {slip_stake * total_odd:.2f}€")
        st.code("\n".join(summary_lines), language="text")

        if st.button("🗑️ Limpar bilhete", use_container_width=True):
            st.session_state["slip"] = []
            st.rerun()
    else:
        st.caption("Carrega em **+ Bilhete** num jogo para montar uma múltipla e calcular retorno e probabilidade.")

logo_uri = _logo_data_uri()
hero_logo_html = (
    f'<img src="{logo_uri}" alt="Betsafe AI" class="brand-logo" />'
    if logo_uri
    else '<span style="font-size:2.4rem;">⚽</span>'
)

st.markdown(
    f"""
    <div class="hero-shell">
        <div class="hero-row">
            <div class="brand-wrap">
                {hero_logo_html}
                <div>
                    <h1 class="brand-title">Betsafe AI</h1>
                    <p class="hero-sub">Edge Score • Top 3 Picks • IA Validada no Bilhete • Odds EU ao vivo</p>
                </div>
            </div>
            <div class="pill-group">
                <span class="live-pill"><span class="live-dot"></span>Odds EU Ativas</span>
                <span class="win-pill mono">{today_str} → {horizon_end_str}</span>
                <span class="win-pill mono">⚡ Bilhete: {slip_count}</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.spinner("A sincronizar odds e emblemas..."):
    matches, _warnings = load_upcoming_window_data(today_str, horizon_end_str)

if not matches:
    st.info(f"Sem jogos disponíveis entre {today_str} e {horizon_end_str}.")
    if _warnings:
        with st.expander("Detalhes da sincronização"):
            for w in _warnings:
                st.caption(f"• {w}")
    st.stop()

all_analyzed = [(m, analyze_match(m)) for m in matches]

if st.session_state["slip"]:
    total_odd_inline = 1.0
    for it in st.session_state["slip"]:
        total_odd_inline *= float(it["odd"])
    with st.expander(f"⚡ O Meu Bilhete ({slip_count} jogos • Odd {total_odd_inline:.2f})", expanded=slip_count >= 2):
        for it in st.session_state["slip"]:
            st.markdown(f"- **{it['match']}** — {it['market']} @ `{float(it['odd']):.2f}`")
        c_a, c_b = st.columns([3, 1])
        with c_a:
            stake_inline = st.number_input("Stake (€)", min_value=1.0, max_value=1000.0, value=10.0, step=1.0, key="inline_stake")
            st.caption(f"Retorno estimado: **{stake_inline * total_odd_inline:.2f} €**")
        with c_b:
            if st.button("Limpar", key="clear_slip_inline", use_container_width=True):
                st.session_state["slip"] = []
                st.rerun()

if st.session_state["active_view"] == TAB_CARDS:
    top3 = sorted(all_analyzed, key=lambda p: _edge_score(p[1]), reverse=True)[:3]
    if top3:
        st.markdown("#### 🏆 Top 3 Picks do Dia")
        tcols = st.columns(3)
        for idx, (tm, tan) in enumerate(top3):
            es = _edge_score(tan)
            pick_lbl = _clean_pick_badge(tan["best_value_pick"])
            with tcols[idx]:
                st.markdown(
                    f'<div class="top-pick-card">'
                    f'<div class="tp-rank">#{idx + 1} • Edge Score {es}/100</div>'
                    f'<div class="tp-teams">{tm["home_team"]} vs {tm["away_team"]}</div>'
                    f'<div class="tp-pick">✓ {pick_lbl}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if st.button("Ver análise →", key=f"top3_{tm['match_id']}", use_container_width=True):
                    st.session_state["selected_match_id"] = tm["match_id"]
                    st.session_state["active_view"] = TAB_DETAIL
                    st.rerun()
        st.markdown("<br>", unsafe_allow_html=True)

competitions_available = sorted({m["competition"] for m in matches})

f1, f2, f3 = st.columns([2.2, 1.3, 1.1])
with f1:
    selected_comps = st.multiselect("Competições", options=competitions_available, default=competitions_available)
with f2:
    search_team = st.text_input("Pesquisar equipa", placeholder="Ex.: Sporting, Real Madrid, Ajax...")
with f3:
    sort_choice = st.selectbox("Ordenar por", options=["Hora", "Edge Score", "Maior EV", "Odd Casa (1)"], index=0)

q_cols = st.columns([1, 1, 1, 1.2, 2.8])
quick_options = ["Todos", "Com EV+", "Golos 2.5+", "⭐ Favoritos"]
for idx, label in enumerate(quick_options):
    with q_cols[idx]:
        is_active = st.session_state["quick_filter"] == label
        if st.button(label, key=f"qf_{label}", use_container_width=True, type="primary" if is_active else "secondary"):
            st.session_state["quick_filter"] = label
            st.rerun()

filtered_matches = [
    m for m in matches
    if (not selected_comps or m["competition"] in selected_comps)
    and (
        not search_team.strip()
        or search_team.strip().lower() in m["home_team"].lower()
        or search_team.strip().lower() in m["away_team"].lower()
    )
]

analyzed_pairs = [(m, analyze_match(m)) for m in filtered_matches]

qf = st.session_state["quick_filter"]
if qf == "Com EV+":
    analyzed_pairs = [(m, an) for m, an in analyzed_pairs if an["best_value_ev_pct"] > 0]
elif qf == "Golos 2.5+":
    analyzed_pairs = [
        (m, an) for m, an in analyzed_pairs
        if any(o["market"] == "Mais de 2.5 Golos" and float(o.get("prob_pct") or 0.0) >= 55.0 for o in an["options_evaluated"])
    ]
elif qf == "⭐ Favoritos":
    analyzed_pairs = [(m, an) for m, an in analyzed_pairs if m["match_id"] in st.session_state["favorites"]]

if sort_choice == "Edge Score":
    analyzed_pairs.sort(key=lambda pair: _edge_score(pair[1]), reverse=True)
elif sort_choice == "Maior EV":
    analyzed_pairs.sort(key=lambda pair: pair[1]["best_value_ev_pct"], reverse=True)
elif sort_choice == "Odd Casa (1)":
    analyzed_pairs.sort(key=lambda pair: pair[0]["odd_home_best"], reverse=True)
else:
    analyzed_pairs.sort(key=lambda pair: pair[0].get("commence_time", ""))

if not analyzed_pairs:
    st.warning("Nenhum jogo corresponde aos filtros ativos. Experimenta voltar a 'Todos'.")
    st.stop()

ev_pos_count = sum(1 for _, an in analyzed_pairs if an["best_value_ev_pct"] > 0)
avg_edge = round(sum(_edge_score(an) for _, an in analyzed_pairs) / len(analyzed_pairs))

st.markdown("<br>", unsafe_allow_html=True)
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="kpi-grid-card kpi-cyan"><div class="kpi-top">Jogos Ativos</div><div class="kpi-val mono">{len(analyzed_pairs)}</div><div class="kpi-hint">na janela selecionada</div></div>', unsafe_allow_html=True)
with k2:
    st.markdown(f'<div class="kpi-grid-card kpi-violet"><div class="kpi-top">Competições</div><div class="kpi-val mono">{len({m["competition"] for m, _ in analyzed_pairs})}</div><div class="kpi-hint">ligas, taças e UEFA</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="kpi-grid-card kpi-amber"><div class="kpi-top">Favoritos</div><div class="kpi-val mono">{len(st.session_state["favorites"])}</div><div class="kpi-hint">Edge médio {avg_edge}/100</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="kpi-grid-card kpi-emerald"><div class="kpi-top">Sinais EV+</div><div class="kpi-val mono">{ev_pos_count}</div><div class="kpi-hint">vantagem vs. mercado</div></div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

nav_col1, nav_col2, _ = st.columns([1.45, 1.85, 4.7])
with nav_col1:
    if st.button(TAB_CARDS, use_container_width=True, key="nav_cards", type="primary" if st.session_state["active_view"] == TAB_CARDS else "secondary"):
        st.session_state["active_view"] = TAB_CARDS
        st.rerun()
with nav_col2:
    if st.button(TAB_DETAIL, use_container_width=True, key="nav_detail", type="primary" if st.session_state["active_view"] == TAB_DETAIL else "secondary"):
        st.session_state["active_view"] = TAB_DETAIL
        st.rerun()

st.markdown("---")

if st.session_state["active_view"] == TAB_CARDS:
    for i in range(0, len(analyzed_pairs), 2):
        cols = st.columns(2)
        for j in range(2):
            if i + j >= len(analyzed_pairs):
                break
            m, an = analyzed_pairs[i + j]
            mid = m["match_id"]
            hora = (m.get("commence_time") or "")[11:16]
            data_hora = f"{m['match_date']} • {hora}".strip(" •")

            top_goal = _top_goal_option(an)
            goal_text = (
                f"<span>Golos/BTTS: <strong>{top_goal['market']}</strong> @ <span class='mono'>{top_goal['odd']:.2f}</span> ({top_goal['prob_pct']}%)</span>"
                if top_goal else "<span>Golos/BTTS: —</span>"
            )

            ai_bundle = _active_ai_bundle(mid, m)
            slip_opt, slip_src = _pick_for_slip(mid, m, an)

            if ai_bundle and isinstance(ai_bundle.get("pick"), dict):
                pick_clean = f"IA: {slip_opt['market']} @ {slip_opt['odd']:.2f} ({slip_opt['prob_pct']:.1f}%)"
            else:
                pick_clean = _clean_pick_badge(an["best_value_pick"])

            es = _edge_score(an)
            ev_val = float(an.get("best_value_ev_pct") or 0.0)

            badges_html = f'<span class="mc-score mono">Score {es}</span>'
            if ev_val > 0:
                badges_html += f'<span class="mc-tag-ev mono">EV +{ev_val:.1f}%</span>'
            if ai_bundle:
                badges_html += '<span class="mc-tag-ai">IA Pronta</span>'

            ph = max(2.0, float(an.get("market_prob_home") or 0.0))
            pd_prob = max(2.0, float(an.get("market_prob_draw") or 0.0))
            pa = max(2.0, float(an.get("market_prob_away") or 0.0))
            total_p = ph + pd_prob + pa
            card_cls = "match-card is-value" if ev_val > 0 else "match-card"

            card_html = (
                f'<div class="{card_cls}">'
                f'<div class="mc-top"><span class="mc-comp">{m["competition"]}</span><div class="pill-group">{badges_html}<span class="mono">{data_hora}</span></div></div>'
                f'<div class="mc-teams">{_logo_img(m.get("home_logo"), 26)}<span>{m["home_team"]}</span><span class="mc-vs">vs</span>{_logo_img(m.get("away_logo"), 26)}<span>{m["away_team"]}</span></div>'
                f'<div class="prob-bar"><div class="prob-h" style="width:{(ph/total_p)*100:.1f}%"></div><div class="prob-d" style="width:{(pd_prob/total_p)*100:.1f}%"></div><div class="prob-a" style="width:{(pa/total_p)*100:.1f}%"></div></div>'
                f'<div class="edge-meter" title="Edge Score {es}/100"><div class="edge-fill" style="width:{es}%"></div></div>'
                f'<div class="mc-odds-row">'
                f'<div class="odd-box"><span class="odd-lbl">1 ({an["market_prob_home"]}%)</span><span class="odd-val">{m["odd_home_best"]:.2f}</span></div>'
                f'<div class="odd-box"><span class="odd-lbl">X ({an["market_prob_draw"]}%)</span><span class="odd-val">{m["odd_draw_best"]:.2f}</span></div>'
                f'<div class="odd-box"><span class="odd-lbl">2 ({an["market_prob_away"]}%)</span><span class="odd-val">{m["odd_away_best"]:.2f}</span></div>'
                f'</div>'
                f'<div class="mc-goal">{goal_text}<span class="mono" style="color:#94a3b8;">Margem {an["overround_pct"]}%</span></div>'
                f'<div class="mc-pick">✓ {pick_clean}</div>'
                f'</div>'
            )

            with cols[j]:
                st.markdown(card_html, unsafe_allow_html=True)
                b1, b2, b3 = st.columns([2.2, 1.2, 0.8])
                with b1:
                    if st.button("Análise →", key=f"open_{mid}", use_container_width=True):
                        st.session_state["selected_match_id"] = mid
                        st.session_state["active_view"] = TAB_DETAIL
                        st.rerun()
                with b2:
                    if st.button("+ Bilhete", key=f"slip_{mid}", use_container_width=True):
                        _add_to_slip(m, slip_opt["market"], slip_opt["odd"], slip_opt["prob_pct"], slip_src)
                        st.toast(f"Adicionado ({slip_src}): {slip_opt['market']} @ {slip_opt['odd']:.2f}")
                        st.rerun()
                with b3:
                    is_fav = mid in st.session_state["favorites"]
                    if st.button("★" if is_fav else "☆", key=f"fav_{mid}", use_container_width=True):
                        if is_fav:
                            st.session_state["favorites"].remove(mid)
                        else:
                            st.session_state["favorites"].add(mid)
                        st.rerun()

else:
    if st.button("← Voltar à grelha", key="back_to_grid"):
        st.session_state["active_view"] = TAB_CARDS
        st.rerun()

    labels = [f"{m['match_date']} • {m['competition']} — {m['home_team']} vs {m['away_team']}" for m, _ in analyzed_pairs]
    ids = [m["match_id"] for m, _ in analyzed_pairs]
    default_idx = ids.index(st.session_state["selected_match_id"]) if st.session_state["selected_match_id"] in ids else 0

    selected_label = st.selectbox("Escolher jogo", options=labels, index=default_idx)
    m, an = analyzed_pairs[labels.index(selected_label)]
    mid = m["match_id"]
    st.session_state["selected_match_id"] = mid
    es = _edge_score(an)
    odds_sig = _odds_signature(m)
    bundle = _active_ai_bundle(mid, m)

    st.markdown(
        f'<div class="detail-banner">'
        f'<div class="mc-top"><span class="mc-comp">{m["competition"]}</span><div class="pill-group"><span class="mc-score mono">Edge Score {es}/100</span><span class="mono">{m["match_date"]} • Odds EU</span></div></div>'
        f'<div class="detail-header">{_logo_img(m.get("home_logo"), 34)}<span>{m["home_team"]}</span><span class="mc-vs">vs</span>{_logo_img(m.get("away_logo"), 34)}<span>{m["away_team"]}</span></div>'
        f'<div class="detail-pick">Recomendação do Motor: {an["best_value_pick"]}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    p1, p2, p3, p4 = st.columns(4)
    p1.metric(f"Casa (1) @ {m['odd_home_best']:.2f}", f"{an['market_prob_home']}%")
    p2.metric(f"Empate (X) @ {m['odd_draw_best']:.2f}", f"{an['market_prob_draw']}%")
    p3.metric(f"Fora (2) @ {m['odd_away_best']:.2f}", f"{an['market_prob_away']}%")
    p4.metric("Margem Casa", f"{an['overround_pct']}%")

    st.markdown('<div class="sim-card">', unsafe_allow_html=True)
    st.markdown("#### 🎯 Simulador de Stake")
    stake = st.slider("Valor simulado (€)", min_value=5, max_value=250, value=20, step=5)
    playable_opts = [o for o in (an.get("options_evaluated") or []) if float(o.get("odd") or 0.0) >= 1.15]
    opt_df = pd.DataFrame([
        {
            "Mercado": o["market"],
            "Odd": o["odd"],
            "Prob. Mercado": f"{o['prob_pct']}%",
            "EV": f"{o['ev_pct']:+.2f}%",
            f"Retorno ({stake}€)": f"{stake * float(o['odd']):.2f} €",
            f"Lucro Esp. ({stake}€)": f"{stake * (float(o['prob']) * float(o['odd']) - 1.0):+.2f} €",
        }
        for o in playable_opts
    ])
    st.dataframe(opt_df, use_container_width=True, hide_index=True)

    chart_df = pd.DataFrame({
        "Prob. Estimada (%)": [o["prob_pct"] for o in playable_opts[:6]],
        "Prob. Implícita (%)": [round(float(o.get("mkt_prob") or 0.0) * 100.0, 1) for o in playable_opts[:6]],
    }, index=[o["market"] for o in playable_opts[:6]])
    st.bar_chart(chart_df, height=230)
    st.markdown("</div>", unsafe_allow_html=True)

    ai_col1, ai_col2 = st.columns([1.6, 1.4])
    with ai_col1:
        if st.button("✨ Gerar Parecer Gemini", key=f"ai_{mid}", use_container_width=True):
            with st.spinner("A gerar parecer estruturado com IA..."):
                st.session_state["ai_bundles"][mid] = get_cached_gemini_bundle(mid, odds_sig, m, an)
                bundle = st.session_state["ai_bundles"][mid]
                st.rerun()

    slip_opt, slip_src = _pick_for_slip(mid, m, an)
    with ai_col2:
        if st.button(f"+ Bilhete ({slip_src})", key=f"ai_slip_{mid}", use_container_width=True):
            _add_to_slip(m, slip_opt["market"], slip_opt["odd"], slip_opt["prob_pct"], slip_src)
            st.toast(f"Adicionado ({slip_src}): {slip_opt['market']} @ {slip_opt['odd']:.2f}")
            st.rerun()

    if bundle:
        st.markdown("---")
        st.markdown(bundle["markdown"])

    with st.expander("📋 Copiar resumo deste jogo"):
        st.code(
            f"Betsafe AI | {m['competition']} ({m['match_date']})\n"
            f"{m['home_team']} vs {m['away_team']}\n"
            f"Odds 1X2: {m['odd_home_best']:.2f} / {m['odd_draw_best']:.2f} / {m['odd_away_best']:.2f}\n"
            f"Pick ativo ({slip_src}): {slip_opt['market']} @ {slip_opt['odd']:.2f}\n"
            f"Edge Score: {es}/100 | Margem: {an['overround_pct']}%",
            language="text",
        )
