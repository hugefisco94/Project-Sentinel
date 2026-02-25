"""Centralized configuration for Project Sentinel."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ──
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SCHEMA_SQL = DATA_DIR / "schema.sql"
SCHEMA2_SQL = DATA_DIR / "Schema2.sql"
SEED_SQL = DATA_DIR / "seed_data.sql"
SIGNALS_JSONL = DATA_DIR / "signals.jsonl"
SIGNAL_SCHEMA = DATA_DIR / "osint_signal.schema.json"
DEFAULT_DB = PROJECT_ROOT / "sentinel.sqlite"

# ── Database ──
DB_BACKEND = os.getenv("SENTINEL_DB_BACKEND", "sqlite")  # "sqlite" or "postgres"
DB_PATH = os.getenv("SENTINEL_DB_PATH", str(DEFAULT_DB))  # SQLite path
DB_NAME = os.getenv("DB_NAME", "sentinel_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))

# ── AI / LLM ──
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:8100/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "sk-elice-litellm-key")
LLM_MODEL = os.getenv("LLM_MODEL", "swarm/gemini-flash")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "30"))

# ── OSINT Collection ──
OSINT_FEEDS = [
    # Google News RSS — reliable, no 403
    "https://news.google.com/rss/search?q=HBM+semiconductor+export+control&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=SK+Hynix+Samsung+chip+restriction&hl=en-US&gl=US&ceid=US:en",
    # BIS (Commerce Department) — public feed
    "https://www.bis.doc.gov/index.php?option=com_content&view=category&id=5&Itemid=367&format=feed&type=rss",
    # CSIS — may 403 from some IPs, kept as fallback
    "https://www.csis.org/feeds/all",
]
OSINT_KEYWORDS = [
    "HBM",
    "high bandwidth memory",
    "SK Hynix",
    "Samsung semiconductor",
    "export control",
    "semiconductor chokepoint",
    "chip restriction",
    "BIS entity list",
    "OFAC sanctions",
    "PLA",
    "SMIC",
]
COLLECTION_TIMEOUT = int(os.getenv("COLLECTION_TIMEOUT", "15"))
OSINT_EXTRA_URLS = [
    # Direct webpage scraping fallbacks
    "https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern",
    "https://www.semiconductors.org/news-events/latest-news/",
]

# ── Risk Thresholds ──
RISK_RED = 0.75
RISK_AMBER = 0.45
RISK_WEIGHTS = {"kinetic": 0.35, "economic": 0.40, "policy": 0.25}
