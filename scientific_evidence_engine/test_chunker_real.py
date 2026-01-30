#!/usr/bin/env python3
"""Teste real: PDF → texto → chunks. Rode: cd scientific_evidence_engine && python test_chunker_real.py"""
import os
import sys
from pathlib import Path

_engine = os.path.dirname(os.path.abspath(__file__))
if _engine not in sys.path:
    sys.path.insert(0, _engine)

from app.processing.pdf_extract import extract_text
from app.processing.chunker import chunk_text

pdf_dir = Path("data/pdfs")
if not pdf_dir.exists():
    print("Pasta data/pdfs não existe.")
    sys.exit(1)
pdfs = list(pdf_dir.glob("*.pdf"))
if not pdfs:
    print("Nenhum PDF em data/pdfs")
    sys.exit(1)
text = extract_text(pdfs[0])
if not text.strip():
    print("Nenhum texto extraído do PDF.")
    sys.exit(1)
chunks = chunk_text(text, doi="10.1016/test", authors="Author et al.", year=2024, page=1)
print("Chunks gerados:", len(chunks))
for i, c in enumerate(chunks[:3]):
    print(f"  {i+1}. chunk_id={c.chunk_id} | len={len(c.text)} | text[:80]=...{c.text[:80]}")
