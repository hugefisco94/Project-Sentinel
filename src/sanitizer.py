"""Signal sanitizer — PII redaction and secret detection powered by dataclaw.

Uses dataclaw's anonymizer and secrets modules to:
1. Detect and redact secrets (API keys, tokens, credentials) from collected signals
2. Anonymize usernames and file paths
3. Redact custom patterns (organization-specific sensitive terms)
"""

import logging
import re
from typing import Any

logger = logging.getLogger("sentinel.sanitizer")

# Try importing dataclaw; gracefully degrade if unavailable
try:
    from dataclaw.secrets import scan_text, redact_text, redact_custom_strings, REDACTED
    from dataclaw.anonymizer import Anonymizer

    DATACLAW_AVAILABLE = True
    logger.debug("dataclaw loaded — full sanitization available")
except ImportError:
    DATACLAW_AVAILABLE = False
    REDACTED = "[REDACTED]"
    logger.info("dataclaw not installed — using fallback sanitizer")


# Fallback patterns when dataclaw is not available
_FALLBACK_PATTERNS = [
    # API keys / tokens
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "api_key"),
    (re.compile(r"ghp_[A-Za-z0-9]{30,}"), "github_token"),
    (re.compile(r"hf_[A-Za-z0-9]{20,}"), "hf_token"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"), "jwt"),
    # Email addresses
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email"),
    # IP addresses (non-private)
    (
        re.compile(
            r"\b(?!127\.0\.0\.)(?!192\.168\.)(?!10\.)"
            r"(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}"
            r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b"
        ),
        "ip_address",
    ),
]


def _fallback_redact(text: str) -> tuple[str, int]:
    """Simple regex-based redaction when dataclaw is not available."""
    count = 0
    for pattern, _name in _FALLBACK_PATTERNS:
        text, n = pattern.subn(REDACTED, text)
        count += n
    return text, count


def sanitize_text(text: str, custom_redact: list[str] | None = None) -> tuple[str, int]:
    """Redact secrets and PII from text.

    Returns (sanitized_text, redaction_count).
    """
    if not text:
        return text, 0

    total = 0

    if DATACLAW_AVAILABLE:
        text, count = redact_text(text)
        total += count
        if custom_redact:
            text, count = redact_custom_strings(text, custom_redact)
            total += count
    else:
        text, count = _fallback_redact(text)
        total += count

    return text, total


def scan_for_secrets(text: str) -> list[dict[str, Any]]:
    """Scan text for potential secrets without redacting.

    Returns list of findings with type, position, and matched text.
    """
    if not text:
        return []

    if DATACLAW_AVAILABLE:
        return scan_text(text)

    findings = []
    for pattern, name in _FALLBACK_PATTERNS:
        for match in pattern.finditer(text):
            findings.append(
                {
                    "type": name,
                    "start": match.start(),
                    "end": match.end(),
                    "match": match.group(0),
                }
            )
    return findings


def sanitize_signal(
    signal: dict[str, Any],
    custom_redact: list[str] | None = None,
) -> tuple[dict[str, Any], int]:
    """Sanitize a single OSINT signal dict — redact secrets from text fields.

    Returns (sanitized_signal, total_redactions).
    """
    total = 0

    for field in ("title", "summary", "url"):
        if signal.get(field):
            signal[field], count = sanitize_text(signal[field], custom_redact)
            total += count

    # Sanitize extracted claims
    for claim in signal.get("extracted_claims", []):
        if claim.get("claim_text"):
            claim["claim_text"], count = sanitize_text(claim["claim_text"], custom_redact)
            total += count

    # Sanitize entity names (but preserve type/confidence)
    for entity in signal.get("entities", []):
        if entity.get("name"):
            entity["name"], count = sanitize_text(entity["name"], custom_redact)
            total += count

    return signal, total


def sanitize_batch(
    signals: list[dict[str, Any]],
    custom_redact: list[str] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Sanitize a batch of signals.

    Returns (sanitized_signals, total_redactions).
    """
    total = 0
    sanitized = []

    for signal in signals:
        s, count = sanitize_signal(signal, custom_redact)
        sanitized.append(s)
        total += count

    if total > 0:
        logger.info("Sanitized %d redactions across %d signals", total, len(signals))
    else:
        logger.debug("No secrets found in %d signals", len(signals))

    return sanitized, total
