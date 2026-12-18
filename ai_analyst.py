from __future__ import annotations

import json
from typing import Any


def analyze_with_gemini(match: dict[str, Any], analysis: dict[str, Any], api_key: str) -> str:
    if not api_key:
        return "ℹ️ GEMINI_API_KEY não configurada."

    payload = {
        "jogo": f"{match['home_team']} vs {match['away_team']}",
        "competicao": match["competition"],
        "data": match["match_date"],
        "odds_reais_melhor_casa": {
            "1": match["odd_home_best"],
            "X": match["odd_draw_best"],
            "2": match["odd_away_best"],
            "over_2_5": match.get("odd_over25_best"),
        },
        "probabilidade_mercado_sem_margem_pct": {
            "1": analysis["market_prob_home"],
            "X": analysis["market_prob_draw"],
            "2": analysis["market_prob_away"],
        },
        "margem_casa_pct": analysis["overround_pct"],
        "casas_analisadas": match["bookmakers_count"],
        "tem_estatisticas_reais": analysis["has_real_stats"],
        "estatisticas_casa": match.get("stats_home"),
        "estatisticas_fora": match.get("stats_away"),
        "melhor_opcao_matematica": analysis["best_value_pick"],
        "ev_estimado_pct": analysis["best_value_ev_pct"],
    }

    prompt = (
        "És um analista quantitativo de apostas desportivas rigoroso e cético. "
        "Analisa APENAS os dados reais em JSON abaixo. NÃO inventes lesões, resultados ou estatísticas que não estejam no JSON. "
        "Se faltarem estatísticas reais das equipas, diz explicitamente que a análise é limitada às odds de mercado. "
        "Responde em português de Portugal de forma curta e direta com:\n"
        "1. **Leitura das Odds Reais** (favorito, margem da casa e equilíbrio)\n"
        "2. **Avaliação de Valor / Risco**\n"
        "3. **Veredicto:** Apostar com cautela / Observar / Evitar\n\n"
        f"Dados:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        return response.text or "A Gemini API devolveu uma resposta vazia."
    except Exception as exc:
        return f"⚠️ **Erro ao chamar a Gemini API:** `{exc}`"