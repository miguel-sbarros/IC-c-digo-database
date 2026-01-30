"""
Literature retrieval via Elsevier/Scopus API.

Dado um QuerySpec, constrói a query de busca, chama a API Scopus
e retorna uma lista de PaperMetadata (apenas entradas com DOI).
A API key pode vir de app.config (carregada do .env) se api_key não for passada.
"""
from typing import List, Optional

import requests

from app import config as app_config
from app.models import PaperMetadata, QuerySpec


SCOPUS_BASE_URL = "https://api.elsevier.com/content/search/scopus"


def build_query(spec: QuerySpec) -> str:
    """
    Constrói a string de busca Scopus a partir do QuerySpec.

    Estratégia (spec §7.2): entidade + parâmetro + sinônimos mínimos.
    Exemplo: "Haber-Bosch" AND efficiency AND (industrial OR process)
    Usa o núcleo da entidade (ex: Haber-Bosch) para não restringir demais.
    """
    parts = []
    # Núcleo da entidade: termo principal entre aspas (ex: "Haber-Bosch" em "Haber-Bosch process")
    entity = spec.entity.strip()
    el = entity.lower()
    if " process" in el:
        core = entity[: el.index(" process")].strip()
    elif " processo" in el:
        core = entity[: el.index(" processo")].strip()
    else:
        core = entity.split()[0] if entity else entity
    entity_clean = f'"{core}"' if core else f'"{entity}"'
    parts.append(entity_clean)

    # Parâmetro (uma palavra ou frase curta)
    param = spec.parameter.strip()
    parts.append(param if len(param.split()) <= 1 else f'"{param}"')

    # Sinônimos mínimos (spec: industrial OR process) para contexto
    or_terms = ["process"]
    for k in spec.keywords[:3]:
        k = k.strip()
        if k and k.lower() not in ("process", "processo", param.lower(), entity.lower()[:20]):
            or_terms.append(k)
    parts.append(f"({' OR '.join(or_terms[:3])})")

    return " AND ".join(parts)


def _entry_to_paper_metadata(entry: dict) -> Optional[PaperMetadata]:
    """Converte um entry da resposta Scopus em PaperMetadata. Retorna None se não tiver DOI."""
    doi = entry.get("prism:doi")
    if not doi or not doi.strip():
        return None

    title = entry.get("dc:title", "").strip() or "Sem título"
    # prism:coverDate é "YYYY-MM-DD"
    cover = entry.get("prism:coverDate", "")
    year = 0
    if cover:
        try:
            year = int(cover[:4])
        except (ValueError, TypeError):
            pass

    # dc:creator pode ser string "Author" ou lista em views mais completas
    creator = entry.get("dc:creator")
    if isinstance(creator, list):
        authors = ", ".join(str(a) for a in creator[:5])
    else:
        authors = (creator or "").strip() or "Unknown"

    abstract = entry.get("dc:description")
    if isinstance(abstract, str):
        abstract = abstract.strip() or None
    else:
        abstract = None

    return PaperMetadata(
        title=title,
        authors=authors,
        year=year,
        doi=doi.strip(),
        abstract=abstract,
        source="scopus",
        pdf_url=None,
    )


def search_scopus(
    spec: QuerySpec,
    api_key: Optional[str] = None,
    count: int = 25,
    sort: str = "date",
) -> List[PaperMetadata]:
    """
    Busca artigos na Scopus a partir do QuerySpec.

    api_key: se None, usa app.config.ELSEVIER_API_KEY (carregada do .env).
    Retorna lista de PaperMetadata com DOI (entradas sem DOI são omitidas).
    Ordenação: recência (sort=date). Quantidade: até count resultados com DOI.
    """
    key = (api_key or getattr(app_config, "ELSEVIER_API_KEY", "") or "").strip()
    if not key:
        return []

    query_str = build_query(spec)
    headers = {
        "X-ELS-APIKey": key,
        "Accept": "application/json",
    }
    params = {
        "query": query_str,
        "count": min(max(count, 1), 50),
        "sort": sort,
        "view": "STANDARD",
    }

    try:
        response = requests.get(SCOPUS_BASE_URL, headers=headers, params=params, timeout=30)
    except requests.RequestException:
        return []

    if response.status_code != 200:
        return []

    try:
        data = response.json()
    except ValueError:
        return []

    entries = data.get("search-results", {}).get("entry", [])
    if not entries:
        return []

    # Garantir que entry seja sempre lista (API às vezes retorna um único objeto)
    if isinstance(entries, dict):
        entries = [entries]

    results = []
    for entry in entries:
        paper = _entry_to_paper_metadata(entry)
        if paper:
            results.append(paper)

    # Ordenar: com DOI já garantido; por ano desc (mais recente primeiro)
    results.sort(key=lambda p: (p.year, p.title), reverse=True)
    return results[:count]
