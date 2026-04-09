"""Testes para selecao final de evidencias."""
import pytest
from app.models import EvidenceItem
from app.evidence.selection import select_final_evidence


def _make_evidence(doi: str, value: str = "97%") -> EvidenceItem:
    return EvidenceItem(quote="test", doi=doi, authors="Test", year=2024, value=value)


class TestSelectFinalEvidence:
    def test_distinct_dois(self):
        candidates = [
            _make_evidence("10.1/1"),
            _make_evidence("10.1/1"),  # duplicata
            _make_evidence("10.1/2"),
        ]
        result = select_final_evidence(candidates, max_items=5)
        assert len(result) == 2
        assert result[0].doi == "10.1/1"
        assert result[1].doi == "10.1/2"

    def test_max_items(self):
        candidates = [_make_evidence(f"10.1/{i}") for i in range(10)]
        result = select_final_evidence(candidates, max_items=3)
        assert len(result) == 3

    def test_prioritize_with_value(self):
        candidates = [
            _make_evidence("10.1/1", value=""),
            _make_evidence("10.1/2", value="97%"),
        ]
        result = select_final_evidence(candidates, max_items=5)
        # O com valor deve vir primeiro
        assert result[0].doi == "10.1/2"

    def test_empty(self):
        assert select_final_evidence([], max_items=5) == []
