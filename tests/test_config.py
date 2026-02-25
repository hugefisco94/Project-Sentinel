"""Tests for configuration module."""

from pathlib import Path

from src.config import (
    PROJECT_ROOT,
    DATA_DIR,
    SCHEMA_SQL,
    SEED_SQL,
    SIGNALS_JSONL,
    DEFAULT_DB,
    OSINT_FEEDS,
    OSINT_KEYWORDS,
    OSINT_EXTRA_URLS,
    RISK_RED,
    RISK_AMBER,
    RISK_WEIGHTS,
)


class TestPaths:
    def test_project_root_exists(self):
        assert PROJECT_ROOT.exists()

    def test_data_dir_exists(self):
        assert DATA_DIR.exists()

    def test_schema_sql_exists(self):
        assert SCHEMA_SQL.exists()

    def test_seed_sql_exists(self):
        assert SEED_SQL.exists()

    def test_project_root_is_absolute(self):
        assert PROJECT_ROOT.is_absolute()

    def test_default_db_under_project(self):
        assert str(DEFAULT_DB).startswith(str(PROJECT_ROOT))


class TestOsintConfig:
    def test_feeds_is_list(self):
        assert isinstance(OSINT_FEEDS, list)
        assert len(OSINT_FEEDS) > 0

    def test_feeds_are_urls(self):
        for feed in OSINT_FEEDS:
            assert feed.startswith("http"), f"Invalid feed URL: {feed}"

    def test_keywords_is_list(self):
        assert isinstance(OSINT_KEYWORDS, list)
        assert len(OSINT_KEYWORDS) > 0

    def test_keywords_contain_hbm(self):
        assert any("hbm" in kw.lower() for kw in OSINT_KEYWORDS)

    def test_extra_urls_is_list(self):
        assert isinstance(OSINT_EXTRA_URLS, list)

    def test_extra_urls_are_urls(self):
        for url in OSINT_EXTRA_URLS:
            assert url.startswith("http"), f"Invalid URL: {url}"


class TestRiskThresholds:
    def test_red_greater_than_amber(self):
        assert RISK_RED > RISK_AMBER

    def test_thresholds_in_range(self):
        assert 0.0 < RISK_AMBER < 1.0
        assert 0.0 < RISK_RED < 1.0

    def test_weights_sum_to_one(self):
        total = sum(RISK_WEIGHTS.values())
        assert abs(total - 1.0) < 0.01, f"Weights sum to {total}, expected ~1.0"

    def test_weights_has_expected_keys(self):
        expected = {"kinetic", "economic", "policy"}
        assert set(RISK_WEIGHTS.keys()) == expected

    def test_weights_all_positive(self):
        for key, value in RISK_WEIGHTS.items():
            assert value > 0, f"Weight {key} should be positive"
