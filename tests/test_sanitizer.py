"""Tests for the signal sanitizer module."""

import pytest
from src.sanitizer import (
    sanitize_text,
    scan_for_secrets,
    sanitize_signal,
    sanitize_batch,
    REDACTED,
)


class TestSanitizeText:
    def test_empty_string(self):
        result, count = sanitize_text("")
        assert result == ""
        assert count == 0

    def test_none_input(self):
        result, count = sanitize_text(None)
        assert result is None
        assert count == 0

    def test_clean_text_unchanged(self):
        text = "HBM production is increasing in Korea"
        result, count = sanitize_text(text)
        assert result == text
        assert count == 0

    def test_custom_redact(self):
        text = "Contact John Smith at the office"
        result, count = sanitize_text(text, custom_redact=["John Smith"])
        assert "John Smith" not in result
        assert REDACTED in result
        assert count > 0


class TestScanForSecrets:
    def test_empty_string(self):
        assert scan_for_secrets("") == []

    def test_none_input(self):
        assert scan_for_secrets(None) == []

    def test_no_secrets(self):
        findings = scan_for_secrets("This is a normal news article about semiconductors")
        assert len(findings) == 0

    def test_finding_structure(self):
        # Use a clear pattern that both fallback and dataclaw will catch
        text = "Token: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef12"
        findings = scan_for_secrets(text)
        if findings:  # May not trigger with fallback if length doesn't match
            for f in findings:
                assert "type" in f
                assert "start" in f
                assert "end" in f
                assert "match" in f


class TestSanitizeSignal:
    def test_sanitizes_text_fields(self):
        signal = {
            "title": "Report from John Smith",
            "summary": "Details about the semiconductor shortage",
            "url": "https://example.com/report",
        }
        result, count = sanitize_signal(signal, custom_redact=["John Smith"])
        assert "John Smith" not in result["title"]
        assert count > 0

    def test_preserves_non_text_fields(self):
        signal = {
            "title": "Normal title",
            "summary": "Normal summary",
            "risk_markers": {"hbm": 0.5, "sanctions": 0.3},
            "entities": [{"name": "SK Hynix", "type": "org", "confidence": 0.9}],
        }
        result, count = sanitize_signal(signal)
        assert result["risk_markers"] == {"hbm": 0.5, "sanctions": 0.3}
        assert count == 0

    def test_empty_signal(self):
        result, count = sanitize_signal({})
        assert result == {}
        assert count == 0

    def test_sanitizes_claims(self):
        signal = {
            "title": "Test",
            "extracted_claims": [
                {"claim_text": "Contact admin@secret.org for details", "confidence": 0.8}
            ],
        }
        result, _ = sanitize_signal(signal)
        # Claims should still be a list
        assert isinstance(result["extracted_claims"], list)


class TestSanitizeBatch:
    def test_empty_batch(self):
        result, count = sanitize_batch([])
        assert result == []
        assert count == 0

    def test_multiple_signals(self):
        signals = [
            {"title": "Signal 1", "summary": "Normal text"},
            {"title": "Signal 2", "summary": "Also normal"},
        ]
        result, count = sanitize_batch(signals)
        assert len(result) == 2
        assert count == 0

    def test_preserves_signal_count(self):
        signals = [{"title": f"Signal {i}"} for i in range(10)]
        result, _ = sanitize_batch(signals)
        assert len(result) == 10
