"""Testes para o modulo de parsing de queries."""
import pytest
from app.query.parser import parse, _detect_language


class TestParse:
    def test_explicit_pt_query(self):
        spec = parse("Me de o parametro Efficiency of the Haber-Bosch process de acordo com referencias")
        assert spec.parameter.lower() != "unknown"
        assert "haber" in spec.entity.lower() or "bosch" in spec.entity.lower()

    def test_english_query(self):
        spec = parse("What is the efficiency of the Haber-Bosch process?")
        assert spec.parameter.lower() in ("efficiency", "eficiência")
        assert "haber" in spec.entity.lower() or "bosch" in spec.entity.lower()

    def test_temperature_query(self):
        spec = parse("What is the temperature of the Claus process?")
        assert spec.parameter.lower() == "temperature"

    def test_pressure_query(self):
        spec = parse("Qual a pressao do processo de sintese de amonia?")
        assert spec.parameter.lower() in ("pressure", "pressao", "pressão")

    def test_empty_query(self):
        spec = parse("")
        assert spec.parameter == "unknown"
        assert spec.entity == "unknown"

    def test_keywords_generated(self):
        spec = parse("Efficiency of the Haber-Bosch process")
        assert len(spec.keywords) > 0

    def test_unit_hint_percent(self):
        spec = parse("Efficiency in % of the Haber-Bosch process")
        assert spec.unit_hint == "%"

    def test_unit_hint_temperature(self):
        spec = parse("Temperature in °C of the Claus process")
        assert spec.unit_hint == "°C"

    def test_known_parameter_detection(self):
        spec = parse("conversion rate of ammonia synthesis")
        assert spec.parameter.lower() in ("conversion", "conversão")

    def test_fischer_tropsch(self):
        spec = parse("What is the selectivity of the Fischer-Tropsch process?")
        assert "fischer" in spec.entity.lower() or "tropsch" in spec.entity.lower()


class TestLanguageDetection:
    def test_portuguese(self):
        assert _detect_language("Me de o parametro eficiencia do processo Haber-Bosch") == "pt"

    def test_english(self):
        assert _detect_language("What is the efficiency of the Haber-Bosch process?") == "en"
