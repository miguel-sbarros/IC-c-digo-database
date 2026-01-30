#!/usr/bin/env python3
"""
Teste real do PDF store: busca artigos na Scopus e baixa PDFs + metadados.

Uso (de dentro de scientific_evidence_engine):

  cd scientific_evidence_engine
  python test_pdf_store_real.py

Requer .env com ELSEVIER_API_KEY.
"""
import os
import sys

_engine = os.path.dirname(os.path.abspath(__file__))
if _engine not in sys.path:
    sys.path.insert(0, _engine)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_engine, ".env"))
    load_dotenv(os.path.join(os.path.dirname(_engine), ".env"))
    load_dotenv()
except ImportError:
    pass

if __name__ == "__main__":
    from app.config import ELSEVIER_API_KEY, PDF_DIR, METADATA_DIR
    from app.query.parser import parse
    from app.retrieval.elsevier import search_scopus
    from app.storage.pdf_store import download_and_store, ensure_dirs

    ensure_dirs(PDF_DIR, METADATA_DIR)
    spec = parse("Me dê o parâmetro Efficiency of the Haber-Bosch process de acordo com referências")
    papers = search_scopus(spec, count=2)
    print("Papers encontrados:", len(papers))
    meta_path = METADATA_DIR / "papers.jsonl"
    results = download_and_store(papers, PDF_DIR, meta_path, ELSEVIER_API_KEY)
    for p, path in results:
        print("-", p.title[:50], "| PDF:", "salvo" if path else "indisponível")
    print("Metadados em:", meta_path)
    print("PDFs em:", PDF_DIR)
