"""Testes para extracao de valores numericos."""
import pytest
from app.evidence.numeric import extract_candidates


class TestExtractCandidates:
    def test_simple_percent(self):
        result = extract_candidates("The efficiency is 97%.")
        assert "97%" in result

    def test_percent_with_decimal(self):
        result = extract_candidates("The efficiency is 97.5%.")
        assert "97.5%" in result

    def test_interval_hyphen(self):
        result = extract_candidates("The range is 95-98%.")
        assert any("95" in r and "98" in r for r in result)

    def test_between_and(self):
        result = extract_candidates("between 95 and 98%")
        assert any("95" in r and "98" in r for r in result)

    def test_from_to(self):
        result = extract_candidates("from 95 to 98%")
        assert any("95" in r and "98" in r for r in result)

    def test_temperature_celsius(self):
        result = extract_candidates("The temperature is 450°C.")
        assert any("450" in r and "°C" in r for r in result)

    def test_temperature_kelvin(self):
        result = extract_candidates("The temperature is 723 K.")
        assert any("723" in r and "K" in r for r in result)

    def test_pressure_bar(self):
        result = extract_candidates("The pressure is 200 bar.")
        assert any("200" in r and "bar" in r for r in result)

    def test_pressure_atm(self):
        result = extract_candidates("Operating at 150 atm.")
        assert any("150" in r and "atm" in r for r in result)

    def test_pressure_mpa(self):
        result = extract_candidates("Pressure of 20 MPa.")
        assert any("20" in r and "MPa" in r for r in result)

    def test_concentration_ppm(self):
        result = extract_candidates("Concentration: 500 ppm.")
        assert any("500" in r and "ppm" in r for r in result)

    def test_plus_minus(self):
        result = extract_candidates("The value is 97.5 ± 0.3%.")
        assert any("±" in r or "97.5" in r for r in result)

    def test_empty_text(self):
        assert extract_candidates("") == []

    def test_no_values(self):
        assert extract_candidates("This is a general statement about chemistry.") == []

    def test_multiple_values(self):
        result = extract_candidates("Temperature of 450°C and pressure of 200 bar.")
        assert len(result) >= 2
