#!/usr/bin/env python3
"""Teste real: pick_quote + minimal_clean. Rode: cd scientific_evidence_engine && python test_selector_cleaning_real.py"""
import os
import sys
from pathlib import Path

_engine = os.path.dirname(os.path.abspath(__file__))
if _engine not in sys.path:
    sys.path.insert(0, _engine)

from app.models import Chunk, QuerySpec
from app.evidence.selector import pick_quote
from app.evidence.cleaning import minimal_clean

spec = QuerySpec(parameter="efficiency", entity="Haber-Bosch", keywords=[])
c = Chunk(
    chunk_id="1",
    doi="10.0/0",
    authors="A",
    year=2024,
    text="Context. The Haber-Bosch process efficiency reached 97%. More.",
)
q = pick_quote(c, spec)
print("Quote:", q)
print("Cleaned:", minimal_clean(q) if q else None)
