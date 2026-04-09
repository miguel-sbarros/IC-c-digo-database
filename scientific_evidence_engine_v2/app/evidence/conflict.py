"""
Deteccao de conflitos.

V2: deteccao pairwise para N evidencias (nao apenas 2),
suporte a mais unidades alem de percentuais, e tolerancia
configuravel para considerar valores como "sobrepostos".
"""
import logging
import re
from typing import List, Optional, Tuple

from app.models import ConflictGroup, ConflictItem, EvidenceItem

logger = logging.getLogger(__name__)

# Tolerancia relativa para considerar valores proximos (5%)
TOLERANCE_RELATIVE = 0.05


def _parse_value_to_range(value: str) -> Optional[Tuple[float, float]]:
    """
    Converte string de valor em intervalo (low, high).

    V2: suporte a ±, multiplas unidades, e notacao mais variada.
    """
    if not value or not value.strip():
        return None
    s = value.strip()

    # ± formato: "97.5 ± 0.3%"
    m = re.search(r"(\d+(?:\.\d+)?)\s*±\s*(\d+(?:\.\d+)?)", s)
    if m:
        try:
            center = float(m.group(1))
            delta = float(m.group(2))
            return (center - delta, center + delta)
        except ValueError:
            pass

    # Intervalo com hifen/en-dash/~: 97-98%, 350-400 K
    m = re.search(r"(\d+(?:\.\d+)?)\s*[–\-~]\s*(\d+(?:\.\d+)?)", s)
    if m:
        try:
            low = float(m.group(1))
            high = float(m.group(2))
            return (min(low, high), max(low, high))
        except ValueError:
            pass

    # Valor simples: 97%, 350 K, 200 bar
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if m:
        try:
            v = float(m.group(1))
            return (v, v)
        except ValueError:
            pass

    return None


def _ranges_overlap(a: Tuple[float, float], b: Tuple[float, float]) -> bool:
    """
    Dois intervalos se sobrepoem se a1 <= b2 e b1 <= a2.

    V2: adiciona tolerancia relativa para valores proximos.
    """
    a1, a2 = a
    b1, b2 = b
    # Calcular tolerancia baseada na magnitude dos valores
    magnitude = max(abs(a2), abs(b2), 1.0)
    tol = magnitude * TOLERANCE_RELATIVE
    return (a1 - tol) <= b2 and (b1 - tol) <= a2


def _extract_unit(value: str) -> str:
    """Extrai a unidade de um valor (para agrupar conflitos por unidade)."""
    units = ["%", "°C", "K", "bar", "atm", "MPa", "kPa", "mol/L", "g/L", "ppm", "kJ", "kW"]
    for u in units:
        if u in value:
            return u
    return ""


def detect_conflicts(evidence: List[EvidenceItem]) -> List[ConflictGroup]:
    """
    Detecta conflitos pairwise entre N evidencias.

    V2: compara todos os pares (nao apenas evidence[0] vs evidence[1]),
    agrupa conflitos, e respeita unidades (so compara valores com mesma unidade).
    """
    if not evidence or len(evidence) < 2:
        return []

    # Agrupar evidencias por unidade para comparar apenas valores compativeis
    by_unit: dict[str, list[tuple[int, EvidenceItem]]] = {}
    for i, e in enumerate(evidence):
        if not e.value:
            continue
        unit = _extract_unit(e.value)
        by_unit.setdefault(unit, []).append((i, e))

    conflict_groups: list[ConflictGroup] = []

    for unit, items in by_unit.items():
        if len(items) < 2:
            continue

        conflicting_items: list[ConflictItem] = []
        has_conflict = False

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                idx_i, e_i = items[i]
                idx_j, e_j = items[j]
                r_i = _parse_value_to_range(e_i.value)
                r_j = _parse_value_to_range(e_j.value)
                if r_i is None or r_j is None:
                    continue
                if not _ranges_overlap(r_i, r_j):
                    has_conflict = True

        if has_conflict:
            # Adicionar todos os itens deste grupo de unidade
            for _, e in items:
                conflicting_items.append(
                    ConflictItem(doi=e.doi, year=e.year, value=e.value)
                )
            unit_label = f" ({unit})" if unit else ""
            summary = f"Os estudos reportam valores diferentes{unit_label} para o parametro."
            conflict_groups.append(
                ConflictGroup(summary=summary, items=conflicting_items)
            )
            logger.info("Conflito detectado: %d itens com valores divergentes%s",
                        len(conflicting_items), unit_label)

    return conflict_groups
