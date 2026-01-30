"""
Evidence retrieval: filtro lexical + numérico + ranking (spec §10).

Dado QuerySpec e lista de Chunk: filtra por entidade + parâmetro + número explícito;
ranqueia por keywords + bônus Results/Discussion/Table, penalidade Abstract;
retorna lista ordenada de Chunk.
"""
from typing import List

from app.evidence.numeric import extract_candidates
from app.models import Chunk, QuerySpec


# Seções com bônus (spec: Results/Discussion/Table)
SECTION_BONUS = {"results", "discussion", "table", "tables"}
# Penalidade forte para Abstract (spec: não exclui totalmente)
SECTION_PENALTY_ABSTRACT = "abstract"


def _entity_terms(spec: QuerySpec) -> List[str]:
    """Termos que contam como entidade: entity + keywords que são parte da entity."""
    terms = []
    if spec.entity and spec.entity.strip():
        terms.append(spec.entity.strip())
    entity_lower = (spec.entity or "").lower()
    for k in spec.keywords or []:
        if not k or not k.strip():
            continue
        kl = k.strip().lower()
        if entity_lower and (kl in entity_lower or entity_lower in kl):
            terms.append(k.strip())
    return terms


def _entity_match(spec: QuerySpec, text: str) -> bool:
    """Chunk contém entidade ou sinônimo (termo de entidade)."""
    text_lower = text.lower()
    for t in _entity_terms(spec):
        if t.lower() in text_lower:
            return True
    return False


def _parameter_match(spec: QuerySpec, text: str) -> bool:
    """Chunk contém parâmetro ou sinônimo."""
    text_lower = text.lower()
    if spec.parameter and spec.parameter.lower() in text_lower:
        return True
    for k in spec.keywords or []:
        if k and k.lower() in text_lower:
            return True
    return False


def _numeric_match(text: str) -> bool:
    """Chunk contém número explícito (percentual/intervalo)."""
    return len(extract_candidates(text)) > 0


def _score(chunk: Chunk, spec: QuerySpec) -> float:
    """Score = hits de keywords + bônus seção - penalidade Abstract."""
    text_lower = chunk.text.lower()
    score = 0.0
    terms = [spec.entity, spec.parameter] + (spec.keywords or [])
    for t in terms:
        if t and t.lower() in text_lower:
            score += 1.0
    section = (chunk.section or "").strip().lower()
    if section in SECTION_BONUS:
        score += 2.0
    if section == SECTION_PENALTY_ABSTRACT:
        score -= 3.0
    return score


def retrieve(spec: QuerySpec, chunks: List[Chunk], top_k: int = 30) -> List[Chunk]:
    """
    Filtra e ranqueia chunks: entidade + parâmetro + número explícito;
    ranking por keywords + bônus Results/Discussion/Table, penalidade Abstract.
    Retorna no máximo top_k chunks ordenados por score (maior primeiro).
    """
    if not chunks:
        return []
    filtered = []
    for ch in chunks:
        if not _entity_match(spec, ch.text):
            continue
        if not _parameter_match(spec, ch.text):
            continue
        if not _numeric_match(ch.text):
            continue
        filtered.append(ch)
    filtered.sort(key=lambda c: _score(c, spec), reverse=True)
    return filtered[:top_k]
