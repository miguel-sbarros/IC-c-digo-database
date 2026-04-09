"""Testes para o modulo de retrieval."""
import pytest
from app.models import Chunk, QuerySpec
from app.rag.retrieve import retrieve, entity_match, parameter_match, numeric_match


def _make_chunk(text: str, doi: str = "10.1/test", section: str | None = None) -> Chunk:
    return Chunk(
        chunk_id="test_1", doi=doi, authors="Test", year=2024,
        section=section, text=text,
    )


def _make_spec(parameter: str = "efficiency", entity: str = "Haber-Bosch process") -> QuerySpec:
    return QuerySpec(
        parameter=parameter, entity=entity,
        keywords=["Haber", "Bosch", "efficiency"],
    )


class TestEntityMatch:
    def test_match(self):
        assert entity_match(_make_spec(), "The Haber-Bosch process is important.") is True

    def test_no_match(self):
        assert entity_match(_make_spec(), "Generic chemistry text.") is False

    def test_partial_match(self):
        assert entity_match(_make_spec(), "Haber studied this reaction.") is True


class TestParameterMatch:
    def test_match(self):
        assert parameter_match(_make_spec(), "The efficiency is high.") is True

    def test_keyword_match(self):
        assert parameter_match(_make_spec(), "Bosch developed the process.") is True

    def test_no_match(self):
        assert parameter_match(
            QuerySpec(parameter="viscosity", entity="unknown", keywords=[]),
            "Temperature is 500K"
        ) is False


class TestNumericMatch:
    def test_percent(self):
        assert numeric_match("The efficiency is 97%.") is True

    def test_temperature(self):
        assert numeric_match("The temperature is 450°C.") is True

    def test_no_number(self):
        assert numeric_match("This is a general statement.") is False


class TestRetrieve:
    def test_basic_retrieval(self):
        spec = _make_spec()
        chunks = [
            _make_chunk("The Haber-Bosch process efficiency is 97%.", section="results"),
            _make_chunk("General chemistry introduction.", section="introduction"),
            _make_chunk("The Haber-Bosch process uses iron catalyst.", section="methods"),
        ]
        result = retrieve(spec, chunks, top_k=10)
        assert len(result) >= 1
        assert "97%" in result[0].text

    def test_empty_chunks(self):
        assert retrieve(_make_spec(), [], top_k=10) == []

    def test_fallback_without_entity(self):
        spec = _make_spec()
        chunks = [
            _make_chunk("Efficiency reached 95% in the reactor.", section="results"),
        ]
        # Nao contem "Haber-Bosch" mas contem parameter + numero
        result = retrieve(spec, chunks, top_k=10)
        # Deve retornar via fallback nivel 3
        assert len(result) >= 1

    def test_section_scoring(self):
        spec = _make_spec()
        chunks = [
            _make_chunk("The Haber-Bosch process efficiency is 90%.", section="abstract"),
            _make_chunk("The Haber-Bosch process efficiency is 97%.", section="results"),
        ]
        result = retrieve(spec, chunks, top_k=10)
        assert len(result) == 2
        # Results devem vir antes de abstract
        assert result[0].section == "results"
