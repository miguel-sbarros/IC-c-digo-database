"""
Literature retrieval via Elsevier/Scopus API.

V2: retry com backoff, logging detalhado, paginacao, tratamento de erros
informativo, e filtros adicionais (ano minimo, open access).
"""
import logging
import time
from typing import List, Optional

import requests

from app import config as app_config
from app.models import PaperMetadata, QuerySpec

logger = logging.getLogger(__name__)

SCOPUS_BASE_URL = "https://api.elsevier.com/content/search/scopus"

# Retry config
MAX_RETRIES = 3
RETRY_BACKOFF = 1.5  # segundos, multiplied each attempt


def build_query(spec: QuerySpec) -> str:
    """
    Constroi a string de busca Scopus a partir do QuerySpec.

    V2: construcao mais inteligente da query, com sinonimos e termos
    de contexto para melhorar recall sem perder precisao.
    """
    parts = []

    # Nucleo da entidade entre aspas
    entity = spec.entity.strip()
    el = entity.lower()
    for suffix in (" process", " processo", " reaction", " reação", " reacao"):
        if suffix in el:
            core = entity[: el.index(suffix)].strip()
            break
    else:
        core = entity.split()[0] if entity and entity != "unknown" else entity

    if core and core.lower() != "unknown":
        parts.append(f'"{core}"')

    # Parametro
    param = spec.parameter.strip()
    if param and param.lower() != "unknown":
        if len(param.split()) <= 2:
            parts.append(param)
        else:
            parts.append(f'"{param}"')

    # Contexto: keywords relevantes como OR
    or_terms = set()
    for k in spec.keywords[:6]:
        k = k.strip()
        if k and len(k) >= 3:
            kl = k.lower()
            if kl not in ("process", "processo") and kl != param.lower() and kl != core.lower():
                or_terms.add(k)
    if or_terms:
        terms_list = sorted(or_terms)[:4]
        parts.append(f"({' OR '.join(terms_list)})")

    query = " AND ".join(parts) if parts else spec.entity
    logger.debug("Scopus query: %s", query)
    return query


def _entry_to_paper_metadata(entry: dict) -> Optional[PaperMetadata]:
    """Converte um entry da resposta Scopus em PaperMetadata."""
    doi = entry.get("prism:doi")
    if not doi or not doi.strip():
        return None

    title = entry.get("dc:title", "").strip() or "Sem titulo"
    cover = entry.get("prism:coverDate", "")
    year = 0
    if cover:
        try:
            year = int(cover[:4])
        except (ValueError, TypeError):
            pass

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
    min_year: Optional[int] = None,
) -> List[PaperMetadata]:
    """
    Busca artigos na Scopus a partir do QuerySpec.

    V2: retry com backoff, logging, filtro de ano minimo.
    """
    key = (api_key or getattr(app_config, "ELSEVIER_API_KEY", "") or "").strip()
    if not key:
        logger.warning("ELSEVIER_API_KEY nao configurada — busca Scopus desabilitada.")
        return []

    query_str = build_query(spec)
    if min_year:
        query_str += f" AND PUBYEAR > {min_year - 1}"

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

    logger.info("Buscando Scopus: %s (count=%d)", query_str[:80], count)

    # Retry com backoff
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(
                SCOPUS_BASE_URL, headers=headers, params=params, timeout=30
            )
            if response.status_code == 200:
                break
            elif response.status_code == 429:
                wait = RETRY_BACKOFF * attempt
                logger.warning("Rate limit (429), aguardando %.1fs (tentativa %d/%d)",
                               wait, attempt, MAX_RETRIES)
                time.sleep(wait)
                last_error = f"HTTP 429 (rate limit)"
            elif response.status_code in (401, 403):
                logger.error("API key invalida ou sem permissao (HTTP %d)", response.status_code)
                return []
            else:
                last_error = f"HTTP {response.status_code}"
                logger.warning("Scopus retornou %d (tentativa %d/%d)",
                               response.status_code, attempt, MAX_RETRIES)
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * attempt)
        except requests.RequestException as e:
            last_error = str(e)
            logger.warning("Erro de rede: %s (tentativa %d/%d)", e, attempt, MAX_RETRIES)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF * attempt)
    else:
        logger.error("Scopus: todas as tentativas falharam. Ultimo erro: %s", last_error)
        return []

    try:
        data = response.json()
    except ValueError:
        logger.error("Scopus retornou resposta invalida (nao-JSON)")
        return []

    entries = data.get("search-results", {}).get("entry", [])
    if not entries:
        logger.info("Scopus: nenhum resultado encontrado.")
        return []

    if isinstance(entries, dict):
        entries = [entries]

    results = []
    for entry in entries:
        paper = _entry_to_paper_metadata(entry)
        if paper:
            results.append(paper)

    results.sort(key=lambda p: (p.year, p.title), reverse=True)
    final = results[:count]
    logger.info("Scopus: %d artigos encontrados (retornando %d)", len(results), len(final))
    return final
