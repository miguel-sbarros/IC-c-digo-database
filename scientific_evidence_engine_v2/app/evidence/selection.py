"""
Selecao final de evidencias: no maximo N itens com DOIs distintos.

V2: permite mais evidencias (ate MAX_EVIDENCE_ITEMS, default 5),
e prioriza evidencias com valor numerico extraido.
"""
from typing import List

from app.models import EvidenceItem


def select_final_evidence(
    candidates: List[EvidenceItem],
    max_items: int = 5,
) -> List[EvidenceItem]:
    """
    Seleciona no maximo max_items EvidenceItems com DOIs distintos.

    V2: prioriza candidatos com valor numerico extraido (value != ""),
    depois os sem valor. Mantém diversidade de DOIs.
    """
    if not candidates or max_items <= 0:
        return []

    # Separar candidatos com e sem valor
    with_value = [c for c in candidates if c.value and c.value.strip()]
    without_value = [c for c in candidates if not c.value or not c.value.strip()]

    seen_dois: set[str] = set()
    result: list[EvidenceItem] = []

    # Primeiro os com valor
    for pool in (with_value, without_value):
        for item in pool:
            doi = (item.doi or "").strip()
            if not doi:
                continue
            if doi in seen_dois:
                continue
            seen_dois.add(doi)
            result.append(item)
            if len(result) >= max_items:
                return result

    return result
