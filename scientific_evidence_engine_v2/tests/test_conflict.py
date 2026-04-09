"""Testes para deteccao de conflitos."""
import pytest
from app.models import EvidenceItem
from app.evidence.conflict import detect_conflicts, _parse_value_to_range, _ranges_overlap


class TestParseValueToRange:
    def test_simple_percent(self):
        assert _parse_value_to_range("97%") == (97.0, 97.0)

    def test_interval(self):
        assert _parse_value_to_range("95-98%") == (95.0, 98.0)

    def test_plus_minus(self):
        result = _parse_value_to_range("97.5 ± 0.3%")
        assert result is not None
        assert abs(result[0] - 97.2) < 0.01
        assert abs(result[1] - 97.8) < 0.01

    def test_empty(self):
        assert _parse_value_to_range("") is None

    def test_temperature(self):
        assert _parse_value_to_range("450°C") == (450.0, 450.0)


class TestRangesOverlap:
    def test_overlap(self):
        assert _ranges_overlap((95, 98), (97, 100)) is True

    def test_no_overlap(self):
        assert _ranges_overlap((10, 15), (90, 95)) is False

    def test_adjacent(self):
        # Com tolerancia, valores proximos se sobrepoem
        assert _ranges_overlap((95, 96), (96, 97)) is True

    def test_same(self):
        assert _ranges_overlap((97, 97), (97, 97)) is True


class TestDetectConflicts:
    def _make_evidence(self, doi: str, value: str, year: int = 2024) -> EvidenceItem:
        return EvidenceItem(quote="test", doi=doi, authors="Test", year=year, value=value)

    def test_no_conflict(self):
        e1 = self._make_evidence("10.1/1", "97%")
        e2 = self._make_evidence("10.1/2", "96%")
        conflicts = detect_conflicts([e1, e2])
        assert len(conflicts) == 0  # 97 vs 96 esta dentro da tolerancia

    def test_clear_conflict(self):
        e1 = self._make_evidence("10.1/1", "90%")
        e2 = self._make_evidence("10.1/2", "15%")
        conflicts = detect_conflicts([e1, e2])
        assert len(conflicts) == 1

    def test_single_evidence(self):
        e1 = self._make_evidence("10.1/1", "97%")
        assert detect_conflicts([e1]) == []

    def test_empty(self):
        assert detect_conflicts([]) == []

    def test_pairwise_three_items(self):
        e1 = self._make_evidence("10.1/1", "90%")
        e2 = self._make_evidence("10.1/2", "15%")
        e3 = self._make_evidence("10.1/3", "88%")
        conflicts = detect_conflicts([e1, e2, e3])
        assert len(conflicts) >= 1

    def test_different_units_no_conflict(self):
        e1 = self._make_evidence("10.1/1", "450°C")
        e2 = self._make_evidence("10.1/2", "200 bar")
        conflicts = detect_conflicts([e1, e2])
        assert len(conflicts) == 0  # Unidades diferentes, nao comparavel
