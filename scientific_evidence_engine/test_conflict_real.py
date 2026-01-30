#!/usr/bin/env python3
"""Teste real: detect_conflicts. Rode: cd scientific_evidence_engine && python test_conflict_real.py"""
import os
import sys
from pathlib import Path

_engine = os.path.dirname(os.path.abspath(__file__))
if _engine not in sys.path:
    sys.path.insert(0, _engine)

from app.models import EvidenceItem
from app.evidence.conflict import detect_conflicts

e1 = EvidenceItem(quote="A", doi="10.1/1", authors="X", year=2024, value="97–98%")
e2 = EvidenceItem(quote="B", doi="10.2/2", authors="Y", year=2023, value="95–96%")
c = detect_conflicts([e1, e2])
print("Conflito:", len(c), c[0].summary if c else None)
if c:
    for item in c[0].items:
        print("  ", item.doi, item.year, item.value)
