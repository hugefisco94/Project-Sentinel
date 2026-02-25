"""AI-powered signal analyzer — uses LLM (AI Swarm) for deeper OSINT interpretation."""

import json
import logging
from typing import Any

from openai import OpenAI

from src.config import LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, LLM_TIMEOUT

logger = logging.getLogger("sentinel.analyzer")

SYSTEM_PROMPT = """You are Project Sentinel's intelligence analyst AI.
You analyze OSINT signals related to semiconductor supply chains, focusing on:
- HBM (High Bandwidth Memory) production and distribution
- Export control compliance and evasion patterns
- Korea-to-China technology diversion risks
- Supply chain chokepoints (SK Hynix, Samsung, TSMC packaging)

For each signal, provide:
1. threat_level: "critical" | "high" | "medium" | "low"
2. risk_adjustment: a dict with adjustments (-0.2 to +0.3) for each risk dimension
3. key_insights: 1-3 sentence analysis
4. recommended_action: what an analyst should do next

Respond ONLY with valid JSON. No markdown, no explanation."""


def create_client() -> OpenAI:
    return OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY, timeout=LLM_TIMEOUT)


def analyze_signal(signal: dict[str, Any], client: OpenAI | None = None) -> dict[str, Any]:
    """Analyze a single OSINT signal using LLM."""
    client = client or create_client()

    prompt = (
        f"Analyze this OSINT signal for HBM supply chain risks:\n\n"
        f"Title: {signal['title']}\n"
        f"Source: {signal.get('source_name', 'unknown')}\n"
        f"Summary: {signal['summary'][:800]}\n"
        f"Current risk_markers: {json.dumps(signal.get('risk_markers', {}))}\n"
        f"Entities: {json.dumps(signal.get('entities', []))}\n"
    )

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=500,
        )
        text = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        analysis = json.loads(text)
        logger.info("LLM analysis: threat=%s for '%s'", analysis.get("threat_level", "?"), signal["title"][:50])
        return analysis

    except json.JSONDecodeError:
        logger.warning("LLM returned non-JSON for signal: %s", signal["title"][:50])
        return {"threat_level": "medium", "key_insights": "LLM parse error", "risk_adjustment": {}}
    except Exception as e:
        logger.error("LLM analysis failed: %s", e)
        return {"threat_level": "unknown", "key_insights": f"Error: {e}", "risk_adjustment": {}}


def analyze_batch(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Analyze multiple signals, returning enriched results."""
    client = create_client()
    results = []

    for signal in signals:
        analysis = analyze_signal(signal, client)

        # Apply risk adjustments
        if "risk_adjustment" in analysis and signal.get("risk_markers"):
            for key, adj in analysis["risk_adjustment"].items():
                if key in signal["risk_markers"]:
                    signal["risk_markers"][key] = max(0.0, min(1.0, signal["risk_markers"][key] + float(adj)))

        enriched = {**signal, "ai_analysis": analysis}
        results.append(enriched)

    return results


def summarize_assessment(risk: dict[str, float], signals_count: int) -> str:
    """Generate a natural-language summary of the risk assessment."""
    client = create_client()

    prompt = (
        f"Summarize this HBM supply chain risk assessment in 3-4 sentences:\n"
        f"- Signals analyzed: {signals_count}\n"
        f"- Composite risk: {risk.get('composite_risk', 0):.3f}\n"
        f"- Kinetic impact: {risk.get('kinetic_impact', 0):.3f}\n"
        f"- Economic impact: {risk.get('economic_impact', 0):.3f}\n"
        f"- Policy impact: {risk.get('policy_impact', 0):.3f}\n"
        f"Write as a professional intelligence briefing. No JSON."
    )

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=300,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error("Summary generation failed: %s", e)
        return f"Risk assessment: composite={risk.get('composite_risk', 0):.3f} from {signals_count} signals."
