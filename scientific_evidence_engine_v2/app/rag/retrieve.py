"""
Evidence retrieval: filtro lexico + numerico + ranking.

V2: scores pre-computados (evita recalcular no sort), filtragem relaxada
com fallback progressivo, scoring mais sofisticado com TF-like weighting,
e bonus por secao agora funciona (secoes detectadas pelo extrator).
"""
import logging
import math
import re
from typing import List

from app.models import Chunk, QuerySpec

logger = logging.getLogger(__name__)

# Secoes com bonus/penalidade
SECTION_SCORES: dict[str, float] = {
    "results": 3.0,
    "discussion": 2.5,
    "tables": 2.0,
    "conclusions": 1.5,
    "methods": 0.5,
    "introduction": -0.5,
    "abstract": -2.0,
    "references": -5.0,
}

# Pattern rapido para detectar numeros (mais leve que extract_candidates)
_HAS_NUMBER = re.compile(r"\d+(?:\.\d+)?\s*(?:%|°C|K\b|bar|atm|MPa|kPa|mol|g/|kg/|ppm|ppb|kJ|kW|MW|W\b)")


def _entity_terms(spec: QuerySpec) -> list[str]:
    """Termos que contam como entidade: entity + keywords relacionados."""
    terms = []
    if spec.entity and spec.entity.strip() and spec.entity.lower() != "unknown":
        terms.append(spec.entity.strip())
        # Adicionar sub-termos da entidade (ex: "Haber-Bosch" de "Haber-Bosch process")
        for part in re.split(r"\s+", spec.entity):
            part = part.strip()
            if len(part) >= 3 and part.lower() not in ("process", "processo", "the", "of"):
                if part not in terms:
                    terms.append(part)
    return terms


def entity_match(spec: QuerySpec, text: str) -> bool:
    """Chunk contem entidade ou sinonimo."""
    text_lower = text.lower()
    for t in _entity_terms(spec):
        if t.lower() in text_lower:
            return True
    return False


def parameter_match(spec: QuerySpec, text: str) -> bool:
    """Chunk contem parametro ou keyword."""
    text_lower = text.lower()
    if spec.parameter and spec.parameter.lower() != "unknown" and spec.parameter.lower() in text_lower:
        return True
    for k in spec.keywords or []:
        if k and len(k) >= 3 and k.lower() in text_lower:
            return True
    return False


def numeric_match(text: str) -> bool:
    """Chunk contem numero explicito com unidade (check rapido)."""
    return bool(_HAS_NUMBER.search(text))


def _score(chunk: Chunk, spec: QuerySpec) -> float:
    """
    Score composto:
    - Keyword hits (com peso decrescente por frequencia)
    - Bonus/penalidade por secao
    - Bonus por recencia do artigo
    - Bonus se numero explicito presente
    """
    text_lower = chunk.text.lower()
    score = 0.0

    # Keyword hits
    all_terms = []
    if spec.entity and spec.entity.lower() != "unknown":
        all_terms.append(spec.entity)
    if spec.parameter and spec.parameter.lower() != "unknown":
        all_terms.append(spec.parameter)
    all_terms.extend(spec.keywords or [])

    for t in all_terms:
        if not t or len(t) < 2:
            continue
        tl = t.lower()
        count = text_lower.count(tl)
        if count > 0:
            # Score logaritmico para evitar dominio por repeticao
            score += 1.0 + math.log2(count) * 0.5

    # Bonus/penalidade por secao
    section = (chunk.section or "").strip().lower()
    if section in SECTION_SCORES:
        score += SECTION_SCORES[section]

    # Bonus leve por recencia (artigos mais recentes tem leve vantagem)
    if chunk.year and chunk.year > 2000:
        score += (chunk.year - 2000) * 0.02

    # Bonus se contem numero explicito
    if _HAS_NUMBER.search(chunk.text):
        score += 1.5

    return score


def retrieve(
    spec: QuerySpec,
    chunks: List[Chunk],
    top_k: int = 60,
) -> List[Chunk]:
    """
    Filtra e ranqueia chunks com fallback progressivo.

    V2: se o filtro estrito retorna poucos resultados, relaxa progressivamente:
    1. entity + parameter + numero
    2. entity + parameter (sem exigir numero)
    3. parameter + numero (sem exigir entity)
    4. qualquer keyword + numero
    """
    if not chunks:
        return []

    # Nivel 1: filtro completo (entity + parameter + numero)
    filtered = [
        ch for ch in chunks
        if entity_match(spec, ch.text)
        and parameter_match(spec, ch.text)
        and numeric_match(ch.text)
    ]
    logger.debug("Retrieve nivel 1 (entity+param+num): %d chunks", len(filtered))

    # Nivel 2: entity + parameter (sem exigir numero)
    if len(filtered) < 5:
        extra = [
            ch for ch in chunks
            if ch not in filtered
            and entity_match(spec, ch.text)
            and parameter_match(spec, ch.text)
        ]
        filtered.extend(extra)
        logger.debug("Retrieve nivel 2 (+entity+param): %d chunks total", len(filtered))

    # Nivel 3: parameter + numero (sem exigir entity exata)
    if len(filtered) < 5:
        extra = [
            ch for ch in chunks
            if ch not in filtered
            and parameter_match(spec, ch.text)
            and numeric_match(ch.text)
        ]
        filtered.extend(extra)
        logger.debug("Retrieve nivel 3 (+param+num): %d chunks total", len(filtered))

    if not filtered:
        logger.warning("Nenhum chunk relevante encontrado apos filtragem.")
        return []

    # Pre-computar scores para sort eficiente
    scored = [(ch, _score(ch, spec)) for ch in filtered]
    scored.sort(key=lambda x: x[1], reverse=True)
    result = [ch for ch, _ in scored[:top_k]]

    logger.info("Retrieve: %d/%d chunks selecionados (top_k=%d)", len(result), len(filtered), top_k)
    return result
