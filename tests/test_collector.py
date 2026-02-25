"""Tests for OSINT collector utility functions."""

import pytest
from src.collector import keyword_score, estimate_risk_markers, extract_entities, utc_now_iso


class TestUtcNowIso:
    def test_returns_string(self):
        result = utc_now_iso()
        assert isinstance(result, str)

    def test_iso_format(self):
        result = utc_now_iso()
        # Should contain date and time separated by T
        assert "T" in result
        # Should end with +00:00 (UTC)
        assert result.endswith("+00:00")

    def test_no_microseconds(self):
        result = utc_now_iso()
        # No dot means no microseconds
        time_part = result.split("T")[1]
        assert "." not in time_part


class TestKeywordScore:
    def test_no_keywords(self):
        score = keyword_score("completely unrelated text about cooking")
        assert score == 0.0

    def test_single_keyword_hit(self):
        score = keyword_score("HBM production is increasing")
        assert 0.0 < score <= 1.0

    def test_multiple_keyword_hits(self):
        text = "HBM export control from SK Hynix affects SMIC and BIS entity list"
        score = keyword_score(text)
        assert score > 0.3  # Multiple hits should raise score

    def test_max_score_capped_at_one(self):
        # Text with every keyword
        text = "HBM high bandwidth memory SK Hynix Samsung semiconductor export control semiconductor chokepoint chip restriction BIS entity list OFAC sanctions PLA SMIC"
        score = keyword_score(text)
        assert score <= 1.0

    def test_case_insensitive(self):
        score_lower = keyword_score("hbm production")
        score_upper = keyword_score("HBM PRODUCTION")
        assert score_lower == score_upper

    def test_empty_string(self):
        score = keyword_score("")
        assert score == 0.0


class TestEstimateRiskMarkers:
    def test_returns_all_categories(self):
        markers = estimate_risk_markers("some text")
        expected_keys = {"hbm", "packaging", "export_controls", "sanctions", "disruption"}
        assert set(markers.keys()) == expected_keys

    def test_all_values_between_0_and_1(self):
        markers = estimate_risk_markers("HBM export control sanction disruption TSMC CoWoS")
        for key, value in markers.items():
            assert 0.0 <= value <= 1.0, f"{key} out of range: {value}"

    def test_hbm_detection(self):
        markers = estimate_risk_markers("SK Hynix increases HBM3E production")
        assert markers["hbm"] > 0.0

    def test_export_controls_detection(self):
        markers = estimate_risk_markers("BIS adds new entity list restrictions")
        assert markers["export_controls"] > 0.0

    def test_sanctions_detection(self):
        markers = estimate_risk_markers("OFAC sanctions target restricted entities")
        assert markers["sanctions"] > 0.0

    def test_packaging_detection(self):
        markers = estimate_risk_markers("TSMC CoWoS advanced packaging interposer")
        assert markers["packaging"] > 0.0

    def test_disruption_detection(self):
        markers = estimate_risk_markers("supply chain risk causes shortage and bottleneck")
        assert markers["disruption"] > 0.0

    def test_empty_text_all_zeros(self):
        markers = estimate_risk_markers("")
        for value in markers.values():
            assert value == 0.0


class TestExtractEntities:
    def test_finds_organizations(self):
        entities = extract_entities("SK Hynix and Samsung are competing in HBM market")
        names = [e["name"] for e in entities]
        assert "SK Hynix" in names
        assert "Samsung" in names

    def test_finds_countries(self):
        entities = extract_entities("China and Taiwan tensions affect Korea semiconductor")
        names = [e["name"] for e in entities]
        assert "China" in names
        assert "Taiwan" in names
        assert "Korea" in names

    def test_finds_technology(self):
        entities = extract_entities("HBM semiconductor technology advances")
        names = [e["name"] for e in entities]
        assert "HBM" in names
        assert "semiconductor" in names

    def test_entity_structure(self):
        entities = extract_entities("TSMC is in Taiwan")
        for entity in entities:
            assert "name" in entity
            assert "type" in entity
            assert "confidence" in entity
            assert isinstance(entity["confidence"], float)
            assert 0.0 <= entity["confidence"] <= 1.0

    def test_empty_text(self):
        entities = extract_entities("")
        assert entities == []

    def test_no_match(self):
        entities = extract_entities("just random unrelated words here")
        assert entities == []

    def test_case_insensitive(self):
        entities_lower = extract_entities("tsmc chip factory")
        entities_upper = extract_entities("TSMC chip factory")
        # Both should find TSMC
        assert len(entities_lower) > 0
        assert len(entities_upper) > 0
