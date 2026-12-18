from __future__ import annotations

import json
import os
import re
from typing import Any

SYSTEM_PROMPT = """
És o motor editorial e quantitativo do Betsafe AI.
Regras inegociáveis:
1. Trabalha EXCLUSIVAMENTE com os dados recebidos no payload (competição, data, equipas, odds 1X2, margem, probabilidades implícitas e options_evaluated).
2. É PROIBIDO inventar xG, estatísticas reais, lesões, suspensões, forma recente, golos esperados ou resultados históricos.
3. Escolhe SEMPRE um mercado que exista literalmente em options_evaluated com odd >= 1.15.
4. Mantém um modo cético: aponta sempre o cenário exato que invalida a tese.
5. Escreve em português de Portugal, claro, direto e sem enchimento.
6. Responde APENAS com um objeto JSON válido com estas chaves:
   - "verdict": frase curta com a leitura principal
   - "market": nome exato do mercado escolhido em options_evaluated
   - "confidence": "baixa" | "media" | "alta"
   - "thesis": 2-3 frases objetivas baseadas nas odds e EV
   - "counter_thesis": 1-2 frases sobre o risco principal / o que invalida
   - "stake_note": 1 frase curta sobre disciplina de banca
""".strip()

DEFAULT_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-3.5-flash-lite",
)


def _playable_options(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    opts = [
        o for o in (analysis.get("options_evaluated") or [])
        if float(o.get("odd") or 0.0) >= 1.15
    ]
    return opts


def _fallback_option(analysis: dict[str, Any]) -> dict[str, Any]:
    opts = _playable_options(analysis)
    if not opts:
        return {
            "market": "Mercado Indisponível",
            "odd": 1.0,
            "prob": 0.0,
            "prob_pct": 0.0,
            "mkt_prob": 0.0,
            "ev_pct": 0.0,
        }
    raw_pick = str(analysis.get("best_value_pick") or "").lower()
    for opt in opts:
        m_low = str(opt.get("market") or "").lower()
        odd_val = float(opt.get("odd") or 0.0)
        if (m_low and m_low in raw_pick) or f"@{odd_val:.2f}" in raw_pick:
            return opt
    return max(opts, key=lambda o: (float(o.get("ev_pct") or -999.0), float(o.get("prob") or 0.0)))


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            return None
    return None


def _match_option(market_name: str, opts: list[dict[str, Any]]) -> dict[str, Any] | None:
    target = (market_name or "").strip().lower()
    if not target:
        return None
    for opt in opts:
        if str(opt.get("market") or "").strip().lower() == target:
            return opt
    for opt in opts:
        m_low = str(opt.get("market") or "").strip().lower()
        if target in m_low or m_low in target:
            return opt
    return None


def _format_markdown(data: dict[str, Any], chosen: dict[str, Any], confidence: str, validated: bool) -> str:
    verdict = str(data.get("verdict") or f"{chosen['market']} @ {chosen['odd']:.2f}").strip()
    thesis = str(data.get("thesis") or "Leitura alinhada com a relação entre probabilidade implícita e odd disponível.").strip()
    counter = str(data.get("counter_thesis") or "Oscilação tardia de odds ou dinâmica atípica do jogo.").strip()
    stake_note = str(data.get("stake_note") or "Mantém exposição controlada e evita perseguir perdas.").strip()
    badge = "Validado no catálogo" if validated else "Ajustado ao catálogo"

    return (
        f"### {verdict}\n"
        f"**Pick ativo:** `{chosen['market']}` @ **`{chosen['odd']:.2f}`** • "
        f"Prob. implícita: **`{float(chosen.get('prob_pct') or 0.0):.1f}%`** • "
        f"EV: **`{float(chosen.get('ev_pct') or 0.0):+.2f}%`** • "
        f"Confiança: **`{confidence}`** ({badge})\n\n"
        f"**Tese:** {thesis}\n\n"
        f"**Modo cético (o que invalida):** {counter}\n\n"
        f"**Disciplina:** {stake_note}"
    )


def _call_gemini(prompt: str, api_key: str, preferred_model: str | None = None) -> tuple[str, str]:
    models = []
    env_model = (os.getenv("GEMINI_MODEL") or "").strip()
    for m in (preferred_model, env_model, *DEFAULT_MODELS):
        if m and m not in models:
            models.append(m)

    last_err: Exception | None = None

    # Caminho 1: SDK oficial google-genai
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        for model_name in models:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
                txt = (resp.text or "").strip()
                if txt:
                    return txt, model_name
            except Exception as exc:
                last_err = exc
                continue
    except Exception as exc:
        last_err = exc

    # Caminho 2: Fallback legado google-generativeai
    try:
        import google.generativeai as genai_legacy

        genai_legacy.configure(api_key=api_key)
        for model_name in models:
            try:
                model = genai_legacy.GenerativeModel(
                    model_name=model_name,
                    system_instruction=SYSTEM_PROMPT,
                )
                resp = model.generate_content(
                    prompt,
                    generation_config={"temperature": 0.2, "response_mime_type": "application/json"},
                )
                txt = (getattr(resp, "text", None) or "").strip()
                if txt:
                    return txt, model_name
            except Exception as exc:
                last_err = exc
                continue
    except Exception as exc:
        last_err = exc

    raise RuntimeError(f"Falha ao contactar Gemini ({last_err})")


def analyze_with_gemini_bundle(
    match: dict[str, Any],
    analysis: dict[str, Any],
    api_key: str,
    model: str | None = None,
) -> dict[str, Any]:
    opts = _playable_options(analysis)
    fallback = _fallback_option(analysis)

    payload = {
        "competition": match.get("competition"),
        "match_date": match.get("match_date"),
        "home_team": match.get("home_team"),
        "away_team": match.get("away_team"),
        "odds_1x2": {
            "home": match.get("odd_home_best"),
            "draw": match.get("odd_draw_best"),
            "away": match.get("odd_away_best"),
        },
        "overround_pct": analysis.get("overround_pct"),
        "engine_best_value_pick": analysis.get("best_value_pick"),
        "options_evaluated": [
            {
                "market": o.get("market"),
                "odd": o.get("odd"),
                "prob_pct": o.get("prob_pct"),
                "mkt_prob_pct": round(float(o.get("mkt_prob") or 0.0) * 100.0, 1),
                "ev_pct": o.get("ev_pct"),
            }
            for o in opts
        ],
    }

    if not api_key:
        pick_obj = {
            **fallback,
            "confidence": "media",
            "source": "motor_sem_chave",
            "model": "none",
        }
        return {
            "ok": False,
            "model": "none",
            "pick": pick_obj,
            "markdown": _format_markdown(
                {
                    "verdict": f"{fallback['market']} @ {float(fallback['odd']):.2f}",
                    "thesis": "Chave Gemini não configurada; a leitura segue a seleção matemática do motor.",
                    "counter_thesis": "Sem parecer editorial da IA disponível neste ambiente.",
                },
                pick_obj,
                "media",
                validated=True,
            ),
        }

    prompt = (
        "Avalia este jogo e devolve o JSON pedido:\n"
        + json.dumps(payload, ensure_ascii=False)
    )

    try:
        raw_text, used_model = _call_gemini(prompt, api_key=api_key, preferred_model=model)
        parsed = _parse_json_object(raw_text) or {}
        matched_opt = _match_option(str(parsed.get("market") or ""), opts)
        validated = matched_opt is not None
        chosen = matched_opt or fallback

        confidence = str(parsed.get("confidence") or "media").strip().lower()
        if confidence not in {"baixa", "media", "alta"}:
            confidence = "media"

        pick_obj = {
            "market": chosen["market"],
            "odd": float(chosen["odd"]),
            "prob": float(chosen.get("prob") or 0.0),
            "prob_pct": float(chosen.get("prob_pct") or 0.0),
            "mkt_prob": float(chosen.get("mkt_prob") or 0.0),
            "ev_pct": float(chosen.get("ev_pct") or 0.0),
            "confidence": confidence,
            "source": "gemini_validado" if validated else "motor_fallback",
            "model": used_model,
        }
        return {
            "ok": True,
            "model": used_model,
            "pick": pick_obj,
            "markdown": _format_markdown(parsed, pick_obj, confidence, validated=validated),
        }
    except Exception as exc:
        pick_obj = {
            **fallback,
            "confidence": "media",
            "source": "motor_fallback",
            "model": "fallback",
        }
        return {
            "ok": False,
            "model": "fallback",
            "pick": pick_obj,
            "markdown": _format_markdown(
                {
                    "verdict": f"{fallback['market']} @ {float(fallback['odd']):.2f}",
                    "thesis": f"Não foi possível obter resposta da IA ({exc}). A usar a escolha verificada do motor.",
                    "counter_thesis": "Tenta novamente mais tarde para atualizar o parecer editorial.",
                },
                pick_obj,
                "media",
                validated=True,
            ),
        }


def analyze_with_gemini(match: dict[str, Any], analysis: dict[str, Any], api_key: str) -> str:
    return analyze_with_gemini_bundle(match, analysis, api_key)["markdown"]
