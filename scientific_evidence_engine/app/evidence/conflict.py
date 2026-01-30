"""
Detecção de conflitos (spec §12).

Há conflito quando dois artigos trazem valores numéricos para o mesmo parâmetro
e os intervalos/valores não se sobrepõem.
"""
import re
from typing import List, Optional, Tuple

from app.models import ConflictGroup, ConflictItem, EvidenceItem


def _parse_value_to_range(value: str) -> Optional[Tuple[float, float]]:
    """
    Converte string de valor (ex: 97%, 97–98%, 95-96%) em intervalo (low, high).

    Retorna (low, high) ou None se não for possível extrair números.
    """
    if not value or not value.strip():
        return None
    s = value.strip()
    # Intervalo com hífen ou en-dash: 97-98%, 97–98%, 95.5 - 96.5%
    m = re.search(r"(\d+(?:\.\d+)?)\s*[–\-]\s*(\d+(?:\.\d+)?)\s?%?", s)
    if m:
        try:
            low = float(m.group(1))
            high = float(m.group(2))
            return (low, high)
        except ValueError:
            pass
    # Percentual simples: 97%, 97.5%
    m = re.search(r"(\d+(?:\.\d+)?)\s?%", s)
    if m:
        try:
            v = float(m.group(1))
            return (v, v)
        except ValueError:
            pass
    return None


def _ranges_overlap(a: Tuple[float, float], b: Tuple[float, float]) -> bool:
    """Dois intervalos [a1,a2] e [b1,b2] se sobrepõem se a1 <= b2 e b1 <= a2."""
    a1, a2 = a
    b1, b2 = b
    return a1 <= b2 and b1 <= a2


def detect_conflicts(evidence: List[EvidenceItem]) -> List[ConflictGroup]:
    """
    Detecta conflito quando duas evidências têm valores/intervalos que não se sobrepõem.

    Retorna lista de ConflictGroup (em V1, no máximo um grupo com os 2 itens).
    Não escolhe "o certo"; apenas expõe que os estudos reportam valores diferentes.
    """
    if not evidence or len(evidence) < 2:
        return []
    e1, e2 = evidence[0], evidence[1]
    r1 = _parse_value_to_range(e1.value) if e1.value else None
    r2 = _parse_value_to_range(e2.value) if e2.value else None
    if r1 is None or r2 is None:
        return []
    if _ranges_overlap(r1, r2):
        return []
    summary = "Os estudos reportam valores diferentes para o parâmetro."
    items = [
        ConflictItem(doi=e1.doi, year=e1.year, value=e1.value),
        ConflictItem(doi=e2.doi, year=e2.year, value=e2.value),
    ]
    return [ConflictGroup(summary=summary, items=items)]
