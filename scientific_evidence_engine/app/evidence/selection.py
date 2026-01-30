"""
Seleção final de evidências: no máximo N itens com DOIs distintos (spec §11.3).

Dada lista de EvidenceItem candidatos (já ordenados, ex.: por retrieval),
retorna no máximo max_items itens com DOIs distintos.
"""
from typing import List

from app.models import EvidenceItem


def select_final_evidence(
    candidates: List[EvidenceItem],
    max_items: int = 2,
) -> List[EvidenceItem]:
    """
    Seleciona no máximo max_items EvidenceItems com DOIs distintos.

    Percorre os candidatos na ordem; para cada DOI ainda não escolhido,
    adiciona o primeiro item com esse DOI. Para quando atingir max_items
    ou esgotar os candidatos.
    """
    if not candidates or max_items <= 0:
        return []
    seen_dois = set()
    result = []
    for item in candidates:
        if not isinstance(item, EvidenceItem):
            continue
        doi = (item.doi or "").strip()
        if not doi:
            continue
        if doi in seen_dois:
            continue
        seen_dois.add(doi)
        result.append(item)
        if len(result) >= max_items:
            break
    return result
