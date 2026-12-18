from __future__ import annotations

import textwrap
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from ai_analyst import analyze_with_gemini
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

TAB_CARDS = "🃏 Grelha de Jogos"
TAB_DETAIL = "🔍 Análise Detalhada + IA"

st.set_page_config(
    page_title="Betsafe AI",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    textwrap.dedent(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

            html, body, [class*="css"] {
                font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            }
            .stApp {
                background: radial-gradient(circle at 12% 0%, #10253b 0%, #090e17 52%, #06090f 100%);
                color: #f8fafc;
            }
            .block-container {
                padding-top: 1.4rem;
                padding-bottom: 2.6rem;
                max-width: 1240px;
            }
            .hero-card {
                background: linear-gradient(125deg, rgba(16, 185, 129, 0.16), rgba(56, 189, 248, 0.10) 60%, rgba(15, 23, 42, 0.55));
                border: 1px solid rgba(148, 163, 184, 0.22);
                border-radius: 20px;
                padding: 1.35rem 1.6rem;
                margin-bottom: 1.2rem;
            }
            .hero-top {
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 0.6rem;
            }
            .hero-title {
                margin: 0;
                font-size: 1.8rem;
                font-weight: 800;
                letter-spacing: -0.025em;
            }
            .hero-badge {
                background: rgba(16, 185, 129, 0.16);
                border: 1px solid rgba(16, 185, 129, 0.35);
                color: #6ee7b7;
                padding: 0.28rem 0.75rem;
                border-radius: 999px;
                font-size: 0.78rem;
                font-weight: 600;
            }
            .hero-sub {
                margin: 0.35rem 0 0 0;
                color: #94a3b8;
                font-size: 0.9rem;
            }
            .kpi-box {
                background: rgba(15, 23, 42, 0.72);
                border: 1px solid rgba(148, 163, 184, 0.16);
                border-radius: 16px;
                padding: 0.95rem 1.15rem;
            }
            .kpi-lbl {
                font-size: 0.72rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                color: #94a3b8;
            }
            .kpi-num {
                font-size: 1.5rem;
                font-weight: 800;
                margin-top: 0.2rem;
            }
            .match-card {
                background: rgba(15, 23, 42, 0.78);
                border: 1px solid rgba(148, 163, 184, 0.16);
                border-radius: 18px;
                padding: 1.05rem 1.25rem;
                margin-bottom: 0.45rem;
                transition: border-color 0.16s ease, transform 0.16s ease;
            }
            .match-card:hover {
                border-color: rgba(16, 185, 129, 0.42);
                transform: translateY(-1px);
            }
            .mc-top {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 0.5rem;
                margin-bottom: 0.45rem;
                font-size: 0.78rem;
                color: #94a3b8;
            }
            .mc-comp {
                background: rgba(56, 189, 248, 0.14);
                color: #7dd3fc;
                border: 1px solid rgba(56, 189, 248, 0.28);
                padding: 0.15rem 0.55rem;
                border-radius: 999px;
                font-weight: 600;
            }
            .mc-teams {
                display: flex;
                align-items: center;
                gap: 0.45rem;
                flex-wrap: wrap;
                font-size: 1.06rem;
                font-weight: 700;
                color: #f8fafc;
                margin-bottom: 0.7rem;
            }
            .mc-vs {
                color: #94a3b8;
                font-weight: 500;
                font-size: 0.9rem;
            }
            .team-crest {
                object-fit: contain;
                vertical-align: middle;
                border-radius: 4px;
                background: rgba(248, 250, 252, 0.06);
                padding: 1px;
            }
            .mc-odds-row {
                display: flex;
                gap: 0.45rem;
                flex-wrap: wrap;
                margin-bottom: 0.7rem;
            }
            .odd-chip {
                background: rgba(30, 41, 59, 0.85);
                border: 1px solid rgba(148, 163, 184, 0.18);
                border-radius: 10px;
                padding: 0.32rem 0.6rem;
                font-size: 0.82rem;
                color: #e2e8f0;
            }
            .odd-chip span {
                color: #94a3b8;
                font-size: 0.74rem;
                margin-right: 0.25rem;
            }
            .mc-goal {
                font-size: 0.8rem;
                color: #cbd5e1;
                margin-bottom: 0.65rem;
            }
            .mc-pick {
                background: rgba(16, 185, 129, 0.14);
                border: 1px solid rgba(16, 185, 129, 0.35);
                color: #6ee7b7;
                border-radius: 12px;
                padding: 0.5rem 0.75rem;
                font-size: 0.84rem;
                font-weight: 600;
                line-height: 1.35;
            }
            .detail-header {
                display: flex;
                align-items: center;
                gap: 0.6rem;
                flex-wrap: wrap;
                font-size: 1.5rem;
                font-weight: 800;
                margin-bottom: 0.25rem;
            }
            .detail-pick {
                background: linear-gradient(90deg, rgba(16, 185, 129, 0.16), rgba(15, 23, 42, 0.8));
                border: 1px solid rgba(16, 185, 129, 0.36);
                border-left: 5px solid #10b981;
                border-radius: 14px;
                padding: 0.95rem 1.2rem;
                margin: 0.75rem 0 1.1rem 0;
                color: #ecfdf5;
                font-weight: 600;
            }
        </style>
        """
    ),
    unsafe_allow_html=True,
)

keys = get_all_keys()
now_lisbon = datetime.now(LISBON_TZ)
today_str = now_lisbon.strftime("%Y-%m-%d")
horizon_end_str = (now_lisbon + timedelta(days=MAX_WINDOW_DAYS)).strftime("%Y-%m-%d")

if "active_view" not in st.session_state:
    st.session_state["active_view"] = TAB_CARDS
if "selected_match_id" not in st.session_state:
    st.session_state["selected_match_id"] = None
if "ai_notes" not in st.session_state:
    st.session_state["ai_notes"] = {}

st.markdown(
    f'<div class="hero-card"><div class="hero-top"><h1 class="hero-title">⚽ Betsafe AI</h1>'
    f'<span class="hero-badge">Janela de 1 dia • {today_str} a {horizon_end_str}</span></div>'
    f'<p class="hero-sub">Leitura visual clara por jogo • Filtro ativo contra odds &lt; 1.15 • 1X2, Dupla Hipótese, Golos e BTTS</p></div>',
    unsafe_allow_html=True,
)


def _logo_img(url: str | None, size: int = 24) -> str:
    if not url:
        return ""
    return (
        f'<img src="{url}" alt="" width="{size}" height="{size}" '
        f'class="team-crest" onerror="this.style.display=\'none\'" />'
    )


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

    fd_matches, w_fd = fetch_football_data_matches(keys["FOOTBALL_DATA_KEY"], start_date)
    warnings.extend(w_fd)

    af_matches, w_af = fetch_apifootball_fixtures(keys["APIFOOTBALL_KEY"], start_date)
    warnings.extend(w_af)

    if filtered_window:
        filtered_window = enrich_matches_with_cross_checks(
            filtered_window,
            fd_matches,
            af_matches,
            af_key=keys["APIFOOTBALL_KEY"],
            max_stat_lookups=20,
            max_logo_lookups=30,
        )
        filtered_window.sort(key=lambda x: x.get("commence_time", ""))

    return filtered_window, warnings


def _clean_pick_badge(raw_pick: str) -> str:
    text = raw_pick or ""
    for prefix in ("Evita odd <1.15 → ", "Melhor leitura: ", "Equilibrado → ", "Alternativa prudente: "):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    return text


with st.spinner("A carregar jogos e emblemas..."):
    matches, warnings = load_upcoming_window_data(today_str, horizon_end_str)

non_404_warnings = [w for w in warnings if "HTTP 404" not in w]
if non_404_warnings:
    with st.expander(f"Avisos ({len(non_404_warnings)})", expanded=False):
        for w in non_404_warnings:
            st.caption(w)

if not matches:
    st.info(f"Sem jogos disponíveis entre {today_str} e {horizon_end_str}.")
    st.stop()

competitions_available = sorted({m["competition"] for m in matches})
c1, c2 = st.columns([2.5, 1.5])
with c1:
    selected_comps = st.multiselect(
        "Competição",
        options=competitions_available,
        default=competitions_available,
    )
with c2:
    search_team = st.text_input("Pesquisar equipa", placeholder="Ex.: Real Madrid, Ajax...")

filtered_matches = [
    m for m in matches
    if (not selected_comps or m["competition"] in selected_comps)
    and (
        not search_team.strip()
        or search_team.strip().lower() in m["home_team"].lower()
        or search_team.strip().lower() in m["away_team"].lower()
    )
]

if not filtered_matches:
    st.warning("Nenhum jogo com os filtros atuais.")
    st.stop()

analyzed_list = [(m, analyze_match(m)) for m in filtered_matches]
real_stats_count = sum(1 for _, an in analyzed_list if an["has_real_stats"])

st.markdown("<br>", unsafe_allow_html=True)
k1, k2, k3 = st.columns(3)
with k1:
    st.markdown(
        f'<div class="kpi-box"><div class="kpi-lbl">Jogos</div><div class="kpi-num">{len(analyzed_list)}</div></div>',
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f'<div class="kpi-box"><div class="kpi-lbl">Competições</div><div class="kpi-num">{len({m["competition"] for m, _ in analyzed_list})}</div></div>',
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f'<div class="kpi-box"><div class="kpi-lbl">Estatísticas Reais</div><div class="kpi-num">{real_stats_count}/{len(analyzed_list)}</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

nav_col1, nav_col2, _ = st.columns([1.4, 1.8, 4.8])
with nav_col1:
    if st.button(TAB_CARDS, use_container_width=True, key="nav_cards"):
        st.session_state["active_view"] = TAB_CARDS
        st.rerun()
with nav_col2:
    if st.button(TAB_DETAIL, use_container_width=True, key="nav_detail"):
        st.session_state["active_view"] = TAB_DETAIL
        st.rerun()

st.markdown("---")

if st.session_state["active_view"] == TAB_CARDS:
    for i in range(0, len(analyzed_list), 2):
        cols = st.columns(2)
        for j in range(2):
            if i + j >= len(analyzed_list):
                break
            m, an = analyzed_list[i + j]
            hora = (m.get("commence_time") or "")[11:16]
            data_hora = f"{m['match_date']} • {hora}".strip(" •")

            goal_opts = [
                o for o in an["options_evaluated"]
                if ("Golos" in o["market"] or "BTTS" in o["market"]) and o["odd"] >= 1.15
            ]
            goal_opts.sort(key=lambda x: x["prob"], reverse=True)
            top_goal = goal_opts[0] if goal_opts else None
            goal_text = (
                f"Golos / BTTS: <strong>{top_goal['market']}</strong> @ {top_goal['odd']:.2f} ({top_goal['prob_pct']}%)"
                if top_goal
                else "Golos / BTTS: —"
            )
            pick_clean = _clean_pick_badge(an["best_value_pick"])

            card_html = (
                f'<div class="match-card">'
                f'<div class="mc-top"><span class="mc-comp">{m["competition"]}</span><span>{data_hora}</span></div>'
                f'<div class="mc-teams">{_logo_img(m.get("home_logo"), 24)}<span>{m["home_team"]}</span>'
                f'<span class="mc-vs">vs</span>{_logo_img(m.get("away_logo"), 24)}<span>{m["away_team"]}</span></div>'
                f'<div class="mc-odds-row">'
                f'<div class="odd-chip"><span>1</span><strong>{m["odd_home_best"]:.2f}</strong></div>'
                f'<div class="odd-chip"><span>X</span><strong>{m["odd_draw_best"]:.2f}</strong></div>'
                f'<div class="odd-chip"><span>2</span><strong>{m["odd_away_best"]:.2f}</strong></div>'
                f'</div>'
                f'<div class="mc-goal">{goal_text}</div>'
                f'<div class="mc-pick">✓ {pick_clean}</div>'
                f'</div>'
            )

            with cols[j]:
                st.markdown(card_html, unsafe_allow_html=True)
                if st.button("Análise detalhada →", key=f"open_{m['match_id']}", use_container_width=True):
                    st.session_state["selected_match_id"] = m["match_id"]
                    st.session_state["active_view"] = TAB_DETAIL
                    st.rerun()

else:
    if st.button("← Voltar à grelha de jogos", key="back_to_grid"):
        st.session_state["active_view"] = TAB_CARDS
        st.rerun()

    labels = [
        f"{m['match_date']} • {m['competition']} — {m['home_team']} vs {m['away_team']}"
        for m, _ in analyzed_list
    ]
    ids = [m["match_id"] for m, _ in analyzed_list]

    default_idx = 0
    if st.session_state["selected_match_id"] in ids:
        default_idx = ids.index(st.session_state["selected_match_id"])

    selected_label = st.selectbox("Jogo selecionado", options=labels, index=default_idx)
    chosen_idx = labels.index(selected_label)
    m, an = analyzed_list[chosen_idx]
    st.session_state["selected_match_id"] = m["match_id"]

    detail_header_html = (
        f'<div class="detail-header">{_logo_img(m.get("home_logo"), 30)}<span>{m["home_team"]}</span>'
        f'<span class="mc-vs">vs</span>{_logo_img(m.get("away_logo"), 30)}<span>{m["away_team"]}</span></div>'
    )
    st.markdown(detail_header_html, unsafe_allow_html=True)
    st.caption(f"{m['competition']} • {m['match_date']} • Estatísticas: {m['stats_source']}")

    st.markdown(
        f'<div class="detail-pick">Recomendação: {an["best_value_pick"]}</div>',
        unsafe_allow_html=True,
    )

    p1, p2, p3 = st.columns(3)
    p1.metric(f"Casa (1) @ {m['odd_home_best']:.2f}", f"{an['market_prob_home']}%")
    p2.metric(f"Empate (X) @ {m['odd_draw_best']:.2f}", f"{an['market_prob_draw']}%")
    p3.metric(f"Fora (2) @ {m['odd_away_best']:.2f}", f"{an['market_prob_away']}%")

    opt_df = pd.DataFrame([
        {
            "Opção": o["market"],
            "Odd": o["odd"],
            "Probabilidade": f"{o['prob_pct']}%",
            "EV": f"{o['ev_pct']:+.2f}%",
        }
        for o in an["options_evaluated"]
        if o["odd"] >= 1.15
    ])
    st.dataframe(opt_df, use_container_width=True, hide_index=True)

    mid = m["match_id"]
    if st.button("Gerar Parecer Gemini", key=f"ai_{mid}"):
        with st.spinner("A gerar parecer..."):
            st.session_state["ai_notes"][mid] = analyze_with_gemini(m, an, keys["GEMINI_API_KEY"])

    if mid in st.session_state["ai_notes"]:
        st.markdown("---")
        st.markdown(st.session_state["ai_notes"][mid])