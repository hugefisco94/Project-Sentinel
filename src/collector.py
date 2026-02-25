"""OSINT signal collector — scrapes web feeds and news for HBM supply chain intelligence."""

import json
import logging
import datetime
from pathlib import Path
from typing import Any

import httpx
import feedparser
from bs4 import BeautifulSoup

from src.config import (
    OSINT_FEEDS,
    OSINT_EXTRA_URLS,
    OSINT_KEYWORDS,
    SIGNALS_JSONL,
    COLLECTION_TIMEOUT,
    SIGNAL_SCHEMA,
)

logger = logging.getLogger("sentinel.collector")


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def keyword_score(text: str) -> float:
    """Score text relevance based on keyword hits (0-1)."""
    text_lower = text.lower()
    hits = sum(1 for kw in OSINT_KEYWORDS if kw.lower() in text_lower)
    return min(1.0, hits / max(len(OSINT_KEYWORDS) * 0.3, 1))


def estimate_risk_markers(text: str) -> dict[str, float]:
    """Heuristic risk marker extraction from text content."""
    t = text.lower()

    def score(*terms: str) -> float:
        hits = sum(1 for term in terms if term in t)
        return min(1.0, hits * 0.3)

    return {
        "hbm": score("hbm", "high bandwidth memory", "hbm3", "hbm3e", "sk hynix", "samsung memory"),
        "packaging": score("packaging", "cowos", "tsmc", "advanced packaging", "2.5d", "interposer"),
        "export_controls": score("export control", "bis", "commerce department", "entity list", "restriction"),
        "sanctions": score("sanction", "ofac", "restricted", "blacklist", "entity list"),
        "disruption": score("disruption", "shortage", "supply chain risk", "chokepoint", "bottleneck"),
    }


def extract_entities(text: str) -> list[dict[str, Any]]:
    """Simple NER-like entity extraction using keyword matching."""
    entities = []
    entity_map = {
        "SK Hynix": ("org", 0.9),
        "Samsung": ("org", 0.8),
        "TSMC": ("org", 0.9),
        "Nvidia": ("org", 0.8),
        "SMIC": ("org", 0.9),
        "Intel": ("org", 0.7),
        "China": ("country", 0.9),
        "Korea": ("country", 0.9),
        "Taiwan": ("country", 0.9),
        "United States": ("country", 0.8),
        "Japan": ("country", 0.8),
        "PLA": ("org", 0.9),
        "BIS": ("org", 0.8),
        "OFAC": ("org", 0.8),
        "HBM": ("technology", 0.9),
        "semiconductor": ("technology", 0.7),
        "export control": ("program", 0.8),
    }
    for name, (etype, conf) in entity_map.items():
        if name.lower() in text.lower():
            entities.append({"name": name, "type": etype, "confidence": conf})
    return entities


def collect_from_rss(feed_url: str, client: httpx.Client) -> list[dict[str, Any]]:
    """Fetch and parse an RSS/Atom feed for relevant signals."""
    signals = []
    try:
        resp = client.get(feed_url, timeout=COLLECTION_TIMEOUT, follow_redirects=True)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)

        for entry in feed.entries[:20]:
            title = entry.get("title", "")
            summary = entry.get("summary", entry.get("description", ""))
            link = entry.get("link", feed_url)

            combined = f"{title} {summary}"
            relevance = keyword_score(combined)
            if relevance < 0.1:
                continue

            # Clean HTML from summary
            if "<" in summary:
                summary = BeautifulSoup(summary, "html.parser").get_text(separator=" ", strip=True)
            summary = summary[:1200]

            signal = {
                "collected_at_utc": utc_now_iso(),
                "source_type": "web",
                "source_name": feed.feed.get("title", feed_url)[:80],
                "url": link,
                "lang": "english",
                "title": title[:300],
                "summary": summary,
                "entities": extract_entities(combined),
                "risk_markers": estimate_risk_markers(combined),
                "extracted_claims": [{"claim_text": title, "confidence": relevance}],
            }
            signals.append(signal)
            logger.info("Collected: %s (relevance=%.2f)", title[:60], relevance)

    except (httpx.HTTPError, httpx.TimeoutException) as e:
        logger.warning("Feed %s failed: %s", feed_url, e)
    except Exception as e:
        logger.error("Unexpected error on %s: %s", feed_url, e)

    return signals


def collect_from_webpage(url: str, client: httpx.Client) -> list[dict[str, Any]]:
    """Scrape a webpage for relevant OSINT content."""
    signals = []
    try:
        resp = client.get(url, timeout=COLLECTION_TIMEOUT, follow_redirects=True)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        title = soup.title.get_text(strip=True) if soup.title else url
        paragraphs = soup.find_all("p")
        text = " ".join(p.get_text(strip=True) for p in paragraphs[:30])

        relevance = keyword_score(f"{title} {text}")
        if relevance < 0.1:
            return signals

        signal = {
            "collected_at_utc": utc_now_iso(),
            "source_type": "web",
            "source_name": url.split("/")[2][:80],
            "url": url,
            "lang": "english",
            "title": title[:300],
            "summary": text[:1200],
            "entities": extract_entities(f"{title} {text}"),
            "risk_markers": estimate_risk_markers(f"{title} {text}"),
            "extracted_claims": [{"claim_text": title, "confidence": relevance}],
        }
        signals.append(signal)

    except (httpx.HTTPError, httpx.TimeoutException) as e:
        logger.warning("Page %s failed: %s", url, e)

    return signals


def run_collection(
    output_path: Path | str | None = None,
    feeds: list[str] | None = None,
    extra_urls: list[str] | None = None,
    append: bool = True,
) -> int:
    """Run OSINT collection from RSS feeds and URLs.

    Returns the number of new signals collected.
    """
    output_path = Path(output_path or SIGNALS_JSONL)
    feeds = feeds or OSINT_FEEDS
    all_signals: list[dict[str, Any]] = []

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    with httpx.Client(headers=headers, follow_redirects=True) as client:
        for feed_url in feeds:
            logger.info("Collecting from feed: %s", feed_url)
            signals = collect_from_rss(feed_url, client)
            all_signals.extend(signals)

        for url in extra_urls or OSINT_EXTRA_URLS:
            logger.info("Scraping page: %s", url)
            signals = collect_from_webpage(url, client)
            all_signals.extend(signals)

    # Sanitize signals — redact secrets and PII via dataclaw
    try:
        from src.sanitizer import sanitize_batch
        all_signals, redaction_count = sanitize_batch(all_signals)
        if redaction_count:
            logger.info("Sanitized %d redactions from collected signals", redaction_count)
    except ImportError:
        pass  # sanitizer optional

    if not all_signals:
        logger.info("No new signals collected")
        return 0

    mode = "a" if append else "w"
    with open(output_path, mode, encoding="utf-8") as f:
        for signal in all_signals:
            f.write(json.dumps(signal, ensure_ascii=False) + "\n")

    logger.info("Collected %d signals → %s", len(all_signals), output_path)
    return len(all_signals)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    count = run_collection()
    print(f"Collected {count} signals")
