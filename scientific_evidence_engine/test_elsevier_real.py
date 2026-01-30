#!/usr/bin/env python3
"""
Teste real da busca Elsevier/Scopus usando a API key do .env.

Uso (a partir da raiz do repositório):

  python scientific_evidence_engine/test_elsevier_real.py

Ou de dentro de scientific_evidence_engine:

  cd scientific_evidence_engine
  python test_elsevier_real.py

Com query customizada:

  python scientific_evidence_engine/test_elsevier_real.py "parâmetro eficiência do processo Haber-Bosch"

O .env pode estar em:
  - scientific_evidence_engine/.env
  - IC-c-digo-database/.env (raiz do repositório)

Conteúdo esperado do .env:
  ELSEVIER_API_KEY=sua_chave_aqui
"""
import os
import sys

# Garante que app seja encontrado (funciona rodando da raiz ou de scientific_evidence_engine)
_engine = os.path.dirname(os.path.abspath(__file__))
_repo_root = os.path.dirname(_engine)
if _engine not in sys.path:
    sys.path.insert(0, _engine)

# Carrega .env antes de importar app (procura no diretório do script e na raiz do repo)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_engine, ".env"))
    load_dotenv(os.path.join(_repo_root, ".env"))
    load_dotenv()  # diretório de trabalho atual
except ImportError:
    pass

if __name__ == "__main__":
    from app.config import ELSEVIER_API_KEY
    from app.query.parser import parse
    from app.retrieval.elsevier import build_query, search_scopus

    query_text = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "Me dê o parâmetro Efficiency of the Haber-Bosch process de acordo com referências"
    )

    if not ELSEVIER_API_KEY:
        print("ERRO: ELSEVIER_API_KEY não encontrada.")
        print("Arquivos .env procurados:")
        print(f"  - {os.path.join(_engine, '.env')}")
        print(f"  - {os.path.join(_repo_root, '.env')}")
        print("  - .env no diretório atual (cwd)")
        print("Conteúdo esperado (uma linha, sem aspas na chave):")
        print("  ELSEVIER_API_KEY=sua_chave_aqui")
        print("Instale python-dotenv se necessário: pip install python-dotenv")
        sys.exit(1)

    print("Query do usuário:", query_text)
    spec = parse(query_text)
    print("QuerySpec:", spec.parameter, "|", spec.entity, "| keywords:", spec.keywords)

    q = build_query(spec)
    print("Query Scopus:", q)
    print()

    print("Buscando na API Scopus...")
    papers = search_scopus(spec, count=5)
    print("Resultados:", len(papers))

    for i, p in enumerate(papers, 1):
        print(f"  {i}. {p.title[:70]}{'...' if len(p.title) > 70 else ''}")
        print(f"     DOI: {p.doi} | Ano: {p.year} | Autores: {p.authors}")
    if not papers:
        print("  (Nenhum resultado ou API key inválida/rede indisponível)")
