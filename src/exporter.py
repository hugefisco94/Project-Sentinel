"""HuggingFace dataset exporter — publish collected signals as structured datasets.

Leverages dataclaw's HuggingFace Hub integration to upload OSINT signals
as a ready-to-use dataset for research and analysis.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("sentinel.exporter")

try:
    from huggingface_hub import HfApi, create_repo

    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False
    logger.info("huggingface_hub not installed — HF export disabled")


def load_signals(signals_path: Path | str) -> list[dict[str, Any]]:
    """Load signals from a JSONL file."""
    signals = []
    path = Path(signals_path)
    if not path.exists():
        logger.warning("Signals file not found: %s", path)
        return signals

    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                signals.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    logger.info("Loaded %d signals from %s", len(signals), path)
    return signals


def signals_to_dataset_rows(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert OSINT signals into flat dataset rows suitable for HuggingFace."""
    rows = []
    for sig in signals:
        risk = sig.get("risk_markers", {})
        entities = sig.get("entities", [])
        claims = sig.get("extracted_claims", [])

        row = {
            "collected_at": sig.get("collected_at_utc", ""),
            "source_type": sig.get("source_type", "web"),
            "source_name": sig.get("source_name", ""),
            "url": sig.get("url", ""),
            "lang": sig.get("lang", "english"),
            "title": sig.get("title", ""),
            "summary": sig.get("summary", "")[:2000],
            # Flatten risk markers
            "risk_hbm": risk.get("hbm", 0.0),
            "risk_packaging": risk.get("packaging", 0.0),
            "risk_export_controls": risk.get("export_controls", 0.0),
            "risk_sanctions": risk.get("sanctions", 0.0),
            "risk_disruption": risk.get("disruption", 0.0),
            # Entity count and top entities
            "entity_count": len(entities),
            "entities_json": json.dumps(entities, ensure_ascii=False),
            # Claims
            "claim_count": len(claims),
            "top_claim": claims[0]["claim_text"] if claims else "",
            "top_claim_confidence": claims[0].get("confidence", 0.0) if claims else 0.0,
            # AI analysis fields (if present)
            "ai_threat_level": sig.get("ai_analysis", {}).get("threat_level", ""),
            "ai_insights": sig.get("ai_analysis", {}).get("key_insights", ""),
        }
        rows.append(row)

    return rows


def export_to_jsonl(
    signals: list[dict[str, Any]],
    output_path: Path | str,
) -> int:
    """Export signals as a flat JSONL dataset file.

    Returns the number of rows written.
    """
    rows = signals_to_dataset_rows(signals)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    logger.info("Exported %d rows → %s", len(rows), output_path)
    return len(rows)


def export_to_huggingface(
    signals: list[dict[str, Any]],
    repo_id: str | None = None,
    token: str | None = None,
    private: bool = True,
) -> str | None:
    """Export signals as a HuggingFace dataset.

    Args:
        signals: List of OSINT signal dicts.
        repo_id: HuggingFace repo (e.g. "username/sentinel-osint-data").
        token: HF API token (falls back to HF_TOKEN env var).
        private: Whether to create a private dataset.

    Returns:
        URL of the published dataset, or None on failure.
    """
    if not HF_AVAILABLE:
        logger.error("huggingface_hub not installed. Run: pip install huggingface_hub")
        return None

    token = token or os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN")
    if not token:
        logger.error("No HuggingFace token. Set HF_TOKEN env var.")
        return None

    repo_id = repo_id or os.getenv("HF_REPO_ID", "")
    if not repo_id:
        logger.error("No repo_id specified. Set HF_REPO_ID env var or pass repo_id.")
        return None

    try:
        api = HfApi(token=token)

        # Create repo if it doesn't exist
        create_repo(repo_id, repo_type="dataset", private=private, token=token, exist_ok=True)

        # Write temp JSONL
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        tmp_path = Path(f"/tmp/sentinel_export_{timestamp}.jsonl")
        export_to_jsonl(signals, tmp_path)

        # Upload
        api.upload_file(
            path_or_fileobj=str(tmp_path),
            path_in_repo=f"data/signals_{timestamp}.jsonl",
            repo_id=repo_id,
            repo_type="dataset",
        )

        # Create/update dataset card
        card_content = f"""---
tags:
- dataclaw
- osint
- supply-chain
- hbm
- semiconductor
license: mit
---

# Project Sentinel — OSINT Signal Dataset

Collected by [Project Sentinel](https://github.com/Swn94/Project-Sentinel), an AI-augmented HBM supply chain monitor.

## Dataset Info
- **Signals**: {len(signals)}
- **Last updated**: {timestamp}
- **Sources**: Google News RSS, think tank feeds, government pages
- **Topics**: HBM, semiconductor export controls, sanctions, supply chain risk

## Fields
| Field | Description |
|-------|-------------|
| collected_at | UTC timestamp of collection |
| title | Signal headline |
| summary | Signal text (max 2000 chars) |
| risk_* | Risk markers (0-1 scale) for HBM, packaging, export controls, sanctions, disruption |
| entities_json | Extracted named entities (orgs, countries, tech) |
| ai_threat_level | AI-assessed threat level |
| ai_insights | AI-generated analysis insights |
"""
        api.upload_file(
            path_or_fileobj=card_content.encode(),
            path_in_repo="README.md",
            repo_id=repo_id,
            repo_type="dataset",
        )

        url = f"https://huggingface.co/datasets/{repo_id}"
        logger.info("Published dataset → %s", url)

        # Cleanup
        tmp_path.unlink(missing_ok=True)

        return url

    except Exception as e:
        logger.error("HuggingFace export failed: %s", e)
        return None
