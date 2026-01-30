#!/usr/bin/env python3
"""Teste real da extração PDF → texto. Rode: cd scientific_evidence_engine && python test_pdf_extract_real.py"""
import os
import sys
from pathlib import Path

_engine = os.path.dirname(os.path.abspath(__file__))
if _engine not in sys.path:
    sys.path.insert(0, _engine)

from app.processing.pdf_extract import extract_text

pdf_dir = Path("data/pdfs")
if not pdf_dir.exists():
    print("Pasta data/pdfs não existe.")
    sys.exit(1)
pdfs = list(pdf_dir.glob("*.pdf"))
if not pdfs:
    print("Nenhum PDF em data/pdfs")
    sys.exit(1)
text = extract_text(pdfs[0])
print("Primeiros 500 chars:", text[:500])
print("Total chars:", len(text))
