"""Tests for the dataset exporter module."""

import json
import tempfile
from pathlib import Path

import pytest
from src.exporter import signals_to_dataset_rows, export_to_jsonl, load_signals


SAMPLE_SIGNAL = {
    "collected_at_utc": "2026-02-25T05:00:00+00:00",
    "source_type": "web",
    "source_name": "Google News",
    "url": "https://news.google.com/example",
    "lang": "english",
    "title": "US tightens HBM export controls",
    "summary": "BIS announced new restrictions on HBM memory exports to China.",
    "entities": [
        {"name": "SK Hynix", "type": "org", "confidence": 0.9},
        {"name": "China", "type": "country", "confidence": 0.9},
    ],
    "risk_markers": {
        "hbm": 0.9,
        "packaging": 0.0,
        "export_controls": 0.9,
        "sanctions": 0.3,
        "disruption": 0.0,
    },
    "extracted_claims": [{"claim_text": "US tightens HBM export controls", "confidence": 0.61}],
}


class TestSignalsToDatasetRows:
    def test_returns_list(self):
        rows = signals_to_dataset_rows([SAMPLE_SIGNAL])
        assert isinstance(rows, list)
        assert len(rows) == 1

    def test_row_has_expected_fields(self):
        rows = signals_to_dataset_rows([SAMPLE_SIGNAL])
        row = rows[0]
        expected_fields = {
            "collected_at",
            "source_type",
            "source_name",
            "url",
            "lang",
            "title",
            "summary",
            "risk_hbm",
            "risk_packaging",
            "risk_export_controls",
            "risk_sanctions",
            "risk_disruption",
            "entity_count",
            "entities_json",
            "claim_count",
            "top_claim",
            "top_claim_confidence",
            "ai_threat_level",
            "ai_insights",
        }
        assert expected_fields.issubset(set(row.keys()))

    def test_flattens_risk_markers(self):
        rows = signals_to_dataset_rows([SAMPLE_SIGNAL])
        row = rows[0]
        assert row["risk_hbm"] == 0.9
        assert row["risk_export_controls"] == 0.9
        assert row["risk_packaging"] == 0.0

    def test_counts_entities(self):
        rows = signals_to_dataset_rows([SAMPLE_SIGNAL])
        assert rows[0]["entity_count"] == 2

    def test_extracts_top_claim(self):
        rows = signals_to_dataset_rows([SAMPLE_SIGNAL])
        assert rows[0]["top_claim"] == "US tightens HBM export controls"
        assert rows[0]["top_claim_confidence"] == 0.61

    def test_handles_missing_claims(self):
        sig = {**SAMPLE_SIGNAL, "extracted_claims": []}
        rows = signals_to_dataset_rows([sig])
        assert rows[0]["top_claim"] == ""
        assert rows[0]["top_claim_confidence"] == 0.0

    def test_handles_missing_risk_markers(self):
        sig = {k: v for k, v in SAMPLE_SIGNAL.items() if k != "risk_markers"}
        rows = signals_to_dataset_rows([sig])
        assert rows[0]["risk_hbm"] == 0.0

    def test_empty_input(self):
        assert signals_to_dataset_rows([]) == []

    def test_summary_truncation(self):
        sig = {**SAMPLE_SIGNAL, "summary": "x" * 5000}
        rows = signals_to_dataset_rows([sig])
        assert len(rows[0]["summary"]) == 2000


class TestExportToJsonl:
    def test_writes_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "test_export.jsonl"
            count = export_to_jsonl([SAMPLE_SIGNAL], out)
            assert count == 1
            assert out.exists()

    def test_row_count_matches(self):
        signals = [SAMPLE_SIGNAL, SAMPLE_SIGNAL, SAMPLE_SIGNAL]
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "test_export.jsonl"
            count = export_to_jsonl(signals, out)
            assert count == 3

    def test_output_is_valid_jsonl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "test_export.jsonl"
            export_to_jsonl([SAMPLE_SIGNAL], out)
            with open(out, encoding="utf-8") as f:
                for line in f:
                    row = json.loads(line)
                    assert isinstance(row, dict)
                    assert "title" in row

    def test_creates_parent_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "sub" / "dir" / "export.jsonl"
            count = export_to_jsonl([SAMPLE_SIGNAL], out)
            assert count == 1
            assert out.exists()


class TestLoadSignals:
    def test_loads_from_jsonl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "signals.jsonl"
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(SAMPLE_SIGNAL) + "\n")
                f.write(json.dumps(SAMPLE_SIGNAL) + "\n")
            signals = load_signals(path)
            assert len(signals) == 2

    def test_skips_blank_lines(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "signals.jsonl"
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(SAMPLE_SIGNAL) + "\n")
                f.write("\n")
                f.write(json.dumps(SAMPLE_SIGNAL) + "\n")
            signals = load_signals(path)
            assert len(signals) == 2

    def test_missing_file(self):
        signals = load_signals("/nonexistent/path.jsonl")
        assert signals == []
