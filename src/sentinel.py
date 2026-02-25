"""Core risk pipeline — processes OSINT signals through the Sentinel assessment engine."""

import json
import sqlite3
import hashlib
import uuid
import datetime
import logging
from pathlib import Path
from typing import Any

from src.config import (
    SCHEMA_SQL,
    SIGNALS_JSONL,
    DEFAULT_DB,
    RISK_RED,
    RISK_AMBER,
    RISK_WEIGHTS,
)

logger = logging.getLogger("sentinel.pipeline")


# ── Utility helpers ──


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def clamp(x: float) -> float:
    """Clamp value to [0, 1]."""
    return max(0.0, min(1.0, x))


# ── Risk computation ──


def compute_chokepoint_status(composite_risk: float) -> str:
    if composite_risk >= RISK_RED:
        return "red"
    if composite_risk >= RISK_AMBER:
        return "amber"
    return "green"


def compute_risk_from_signal(signal: dict[str, Any], node_criticality: float) -> dict[str, float]:
    rm = signal["risk_markers"]

    kinetic = clamp(0.15 + 0.55 * rm["disruption"] + 0.30 * rm["export_controls"])
    economic = clamp(0.10 + 0.60 * rm["hbm"] + 0.30 * rm["packaging"])
    policy = clamp(0.10 + 0.70 * rm["export_controls"] + 0.20 * rm.get("sanctions", 0.0))

    amp = 0.6 + 0.4 * node_criticality
    kinetic *= amp
    economic *= amp
    policy *= amp

    composite = clamp(
        RISK_WEIGHTS["kinetic"] * kinetic + RISK_WEIGHTS["economic"] * economic + RISK_WEIGHTS["policy"] * policy
    )

    return {
        "kinetic_impact": clamp(kinetic),
        "economic_impact": clamp(economic),
        "policy_impact": clamp(policy),
        "composite_risk": clamp(composite),
    }


# ── Database operations ──


def ensure_schema(conn: sqlite3.Connection, schema_path: Path | str) -> None:
    schema_path = Path(schema_path)
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    conn.commit()
    logger.info("Schema initialized from %s", schema_path)


def seed_supply_chain(conn: sqlite3.Connection) -> None:
    """Insert default supply chain nodes if table is empty."""
    cur = conn.execute("SELECT COUNT(*) FROM supply_chain_node")
    if cur.fetchone()[0] > 0:
        return

    nodes = [
        ("node_nvidia_hq", "Nvidia HQ", "ip_holder", "US", None, 0.3, 0, None),
        ("node_sk_hynix", "SK Hynix", "memory_maker", "KR", None, 0.95, 1, "Primary HBM3E producer"),
        ("node_samsung_semi", "Samsung Semiconductor", "memory_maker", "KR", None, 0.90, 1, "HBM3 producer"),
        ("node_tsmc", "TSMC", "fab", "TW", None, 0.85, 1, "Advanced node fabrication"),
        ("node_amkor", "Amkor Technology", "packaging", "KR", None, 0.70, 0, "Advanced packaging"),
        ("node_dubai_proxy", "Dubai Electronics LLC", "logistics", "AE", None, 0.80, 0, "Suspected proxy entity"),
        (
            "node_packaging_chokepoint_001",
            "CoWoS Packaging Hub",
            "packaging",
            "TW",
            None,
            0.92,
            1,
            "Critical packaging chokepoint",
        ),
        ("node_smic", "SMIC", "fab", "CN", None, 0.60, 0, "Entity List restricted"),
        ("node_chengdu_inst", "Chengdu Research Inst", "end_user", "CN", None, 0.95, 0, "PLA-linked entity"),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO supply_chain_node "
        "(node_id, node_name, node_type, country_code, parent_org, criticality_score, chokepoint_flag, notes) "
        "VALUES (?,?,?,?,?,?,?,?)",
        nodes,
    )
    conn.commit()
    logger.info("Seeded %d supply chain nodes", len(nodes))


def upsert_signal(conn: sqlite3.Connection, signal: dict[str, Any]) -> str:
    raw_json = json.dumps(signal, ensure_ascii=False, separators=(",", ":"))
    sha = sha256_text(raw_json)

    row = conn.execute("SELECT signal_id FROM osint_signal WHERE sha256 = ?", (sha,)).fetchone()
    if row:
        return row[0]

    signal_id = new_id("sig")
    conn.execute(
        """INSERT INTO osint_signal
           (signal_id, collected_at_utc, source_type, source_name, url, lang, title, summary, raw_json, sha256)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            signal_id,
            signal["collected_at_utc"],
            signal["source_type"],
            signal.get("source_name", "unknown"),
            signal["url"],
            signal.get("lang", "english"),
            signal["title"],
            signal["summary"],
            raw_json,
            sha,
        ),
    )
    conn.commit()
    return signal_id


def link_signal(
    conn: sqlite3.Connection,
    signal_id: str,
    node_id: str | None = None,
    entity_id: str | None = None,
    confidence: float = 0.6,
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO signal_link (link_id, signal_id, node_id, entity_id, mention_confidence) "
        "VALUES (?,?,?,?,?)",
        (new_id("lnk"), signal_id, node_id, entity_id, float(confidence)),
    )
    conn.commit()


def get_node_criticality(conn: sqlite3.Connection, node_id: str) -> float:
    row = conn.execute("SELECT criticality_score FROM supply_chain_node WHERE node_id = ?", (node_id,)).fetchone()
    return float(row[0]) if row else 0.5


def write_assessment(
    conn: sqlite3.Connection, adversary_node: str, evidence_ids: list[str], risk: dict[str, float]
) -> str:
    assessment_id = new_id("asmt")
    conn.execute(
        """INSERT INTO risk_assessment
           (assessment_id, assessed_at_utc, adversary_node, chokepoint_status,
            kinetic_impact, economic_impact, policy_impact, composite_risk, evidence_json)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            assessment_id,
            utc_now_iso(),
            adversary_node,
            compute_chokepoint_status(risk["composite_risk"]),
            risk["kinetic_impact"],
            risk["economic_impact"],
            risk["policy_impact"],
            risk["composite_risk"],
            json.dumps({"signal_ids": evidence_ids}, ensure_ascii=False),
        ),
    )
    conn.commit()
    logger.info(
        "Assessment %s: status=%s risk=%.3f",
        assessment_id,
        compute_chokepoint_status(risk["composite_risk"]),
        risk["composite_risk"],
    )
    return assessment_id


# ── Main pipeline ──


def run_pipeline(
    db_path: str | Path | None = None,
    schema_path: str | Path | None = None,
    signals_path: str | Path | None = None,
    adversary_node: str = "node_packaging_chokepoint_001",
) -> dict[str, Any]:
    """Execute the full Sentinel risk assessment pipeline.

    Returns a summary dict with assessment results.
    """
    db_path = Path(db_path or DEFAULT_DB)
    schema_path = Path(schema_path or SCHEMA_SQL)
    signals_path = Path(signals_path or SIGNALS_JSONL)

    if not signals_path.exists():
        raise FileNotFoundError(f"Signals file not found: {signals_path}")

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        ensure_schema(conn, schema_path)
        seed_supply_chain(conn)

        node_criticality = get_node_criticality(conn, adversary_node)
        evidence_ids: list[str] = []
        aggregated = {"kinetic_impact": 0.0, "economic_impact": 0.0, "policy_impact": 0.0, "composite_risk": 0.0}
        processed = 0

        with open(signals_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    signal = json.loads(line)
                except json.JSONDecodeError as e:
                    logger.warning("Skipping malformed signal: %s", e)
                    continue

                signal_id = upsert_signal(conn, signal)
                evidence_ids.append(signal_id)
                link_signal(conn, signal_id, node_id=adversary_node, confidence=0.65)

                risk = compute_risk_from_signal(signal, node_criticality)
                for k in aggregated:
                    aggregated[k] = max(aggregated[k], risk[k])
                processed += 1

        assessment_id = write_assessment(conn, adversary_node, evidence_ids, aggregated)

        return {
            "assessment_id": assessment_id,
            "signals_processed": processed,
            "adversary_node": adversary_node,
            "chokepoint_status": compute_chokepoint_status(aggregated["composite_risk"]),
            **aggregated,
        }
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    result = run_pipeline()
    print(json.dumps(result, indent=2))
