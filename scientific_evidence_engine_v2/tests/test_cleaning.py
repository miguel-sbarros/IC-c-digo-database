"""Testes para limpeza de texto."""
import pytest
from app.evidence.cleaning import minimal_clean


class TestMinimalClean:
    def test_normalize_spaces(self):
        assert minimal_clean("too   many   spaces") == "too many spaces"

    def test_fix_hyphenation(self):
        assert minimal_clean("effi-\nciency") == "efficiency"

    def test_normalize_newlines(self):
        assert minimal_clean("line1\n\n\nline2") == "line1 line2"

    def test_normalize_dashes(self):
        result = minimal_clean("97\u201398%")  # en-dash
        assert "97-98%" == result

    def test_normalize_quotes(self):
        result = minimal_clean("\u201chello\u201d")
        assert result == '"hello"'

    def test_empty(self):
        assert minimal_clean("") == ""

    def test_none(self):
        assert minimal_clean(None) == ""
