"""Testes para selecao de quotes."""
import pytest
from app.models import Chunk, QuerySpec
from app.evidence.selector import pick_quote, _split_sentences


class TestSplitSentences:
    def test_basic(self):
        result = _split_sentences("First sentence. Second sentence. Third.")
        assert len(result) == 3

    def test_abbreviation(self):
        result = _split_sentences("Fig. 1 shows the result. The value is 97%.")
        # "Fig." nao deve quebrar a frase
        assert len(result) == 2

    def test_empty(self):
        assert _split_sentences("") == []

    def test_single(self):
        result = _split_sentences("Only one sentence here.")
        assert len(result) == 1


class TestPickQuote:
    def test_all_elements(self):
        spec = QuerySpec(parameter="efficiency", entity="Haber-Bosch", keywords=[])
        chunk = Chunk(
            chunk_id="1", doi="10.0/0", authors="A", year=2024,
            text="Context. The Haber-Bosch process efficiency reached 97%. More text.",
        )
        quote = pick_quote(chunk, spec)
        assert quote is not None
        assert "97%" in quote

    def test_no_number(self):
        spec = QuerySpec(parameter="efficiency", entity="Haber-Bosch", keywords=[])
        chunk = Chunk(
            chunk_id="1", doi="10.0/0", authors="A", year=2024,
            text="The Haber-Bosch process efficiency is discussed.",
        )
        assert pick_quote(chunk, spec) is None

    def test_fallback_without_entity(self):
        spec = QuerySpec(parameter="efficiency", entity="Haber-Bosch", keywords=["efficiency"])
        chunk = Chunk(
            chunk_id="1", doi="10.0/0", authors="A", year=2024,
            text="The process efficiency reached 97% in laboratory conditions.",
        )
        # Fallback: parameter + numero sem entidade exata
        quote = pick_quote(chunk, spec)
        assert quote is not None

    def test_empty_chunk(self):
        spec = QuerySpec(parameter="efficiency", entity="Haber-Bosch", keywords=[])
        chunk = Chunk(chunk_id="1", doi="10.0/0", authors="A", year=2024, text="")
        assert pick_quote(chunk, spec) is None
