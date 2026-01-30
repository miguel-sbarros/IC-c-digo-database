"""
Query understanding: string do usuário → QuerySpec.

V1: heurística + regex (sem LLM) para extrair parameter, entity, unit_hint e keywords.
Sempre retorna parameter e entity preenchidos (fallback "unknown" se não detectar).
"""
import re
from typing import List, Optional, Tuple

from app.models import QuerySpec


# Padrões para detectar parâmetro e entidade
PARAMETER_PATTERNS = [
    # "parâmetro X" / "parameter X" / "parâmetro X do/da" / "parameter X of the"
    re.compile(
        r"(?:parâmetro|parameter)\s+([^\s]+(?:\s+[^\s]+)?(?:\s+[^\s]+)?)\s+(?:do|da|of\s+the|de)\s+(.+)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:parâmetro|parameter)\s+([^\s]+(?:\s+[^\s]+)?)\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:parâmetro|parameter)\s+([^\s]+(?:\s+[^\s]+)?)\s+(?:de|do|da|em)\s",
        re.IGNORECASE,
    ),
]

# "X of the Y process" / "X do processo Y"
ENTITY_PATTERNS = [
    re.compile(r"(?:of\s+the|do\s+processo?|da)\s+(.+?)(?:\s+process)?(?:\s+de\s+acordo|\s*$)", re.IGNORECASE | re.DOTALL),
    re.compile(r"(?:processo|process)\s+([A-Za-z0-9\s\-]+?)(?:\s+de\s+acordo|\s*$)", re.IGNORECASE),
    re.compile(r"(?:reator|reactor|síntese|synthesis)\s+(?:de\s+)?([A-Za-z0-9\s\-]+)", re.IGNORECASE),
]

# Unidade: %, percentual, percent
UNIT_PATTERNS = [
    (re.compile(r"%|percent|percentual|em\s*%", re.IGNORECASE), "%"),
    (re.compile(r"\bpercent\b", re.IGNORECASE), "percent"),
]


def _extract_parameter_and_entity(text: str) -> Tuple[str, str]:
    """Extrai parameter e entity da query. Retorna (parameter, entity)."""
    text = text.strip()
    if not text:
        return "unknown", "unknown"

    parameter = ""
    entity = ""

    # Caso explícito: "parâmetro Efficiency of the Haber-Bosch process (de acordo...)"
    m = re.search(
        r"(?:parâmetro|parameter)\s+(\w+)\s+of\s+the\s+([A-Za-z0-9\s\-]+?)\s+process(?:\s+de\s+acordo|\s*$)",
        text,
        re.IGNORECASE,
    )
    if m:
        parameter = m.group(1).strip()
        entity = (m.group(2).strip() + " process").strip()
        return parameter, entity

    # Tentar "parâmetro X of the Y process" / "parâmetro X do processo Y"
    for pat in PARAMETER_PATTERNS:
        m = pat.search(text)
        if m:
            parameter = m.group(1).strip()
            if m.lastindex >= 2 and m.group(2):
                entity = m.group(2).strip()
            break

    # Fallback: primeiro grupo após "parâmetro/parameter"
    if not parameter:
        m = re.search(r"(?:parâmetro|parameter)\s+(\w+(?:\s+\w+)?)", text, re.IGNORECASE)
        if m:
            parameter = m.group(1).strip()

    # Entidade: "Haber-Bosch process", "processo Haber-Bosch", "reactor de amônia"
    if not entity:
        for pat in ENTITY_PATTERNS:
            m = pat.search(text)
            if m:
                entity = m.group(1).strip()
                entity = re.sub(r"\s+", " ", entity).strip()
                if len(entity) > 1:
                    break

    # Fallback entidade: procurar "X process" ou "processo X"
    if not entity:
        m = re.search(r"((?:Haber-Bosch|ammonia|amônia|reactor|reator)[\w\s\-]*)", text, re.IGNORECASE)
        if m:
            entity = m.group(1).strip()

    # Fallback parameter: primeira palavra significativa após "parâmetro" ou "parameter"
    if not parameter:
        m = re.search(r"(?:parâmetro|parameter)\s+(\w+)", text, re.IGNORECASE)
        if m:
            parameter = m.group(1).strip()
        else:
            # Último recurso: palavras comuns de parâmetro
            for w in ["efficiency", "eficiência", "conversion", "conversão", "concentration", "concentração"]:
                if w in text.lower():
                    parameter = w
                    break

    if not parameter:
        parameter = "unknown"
    if not entity:
        entity = "unknown"

    # Limpar entidade: remover "de acordo com referências" e similares (não fazem parte da entidade)
    entity = re.sub(r"\s+de\s+acordo\s+com\s+referências?\s*$", "", entity, flags=re.IGNORECASE).strip()
    entity = re.sub(r"\s+according\s+to\s+references?\s*$", "", entity, flags=re.IGNORECASE).strip()
    # Manter no máximo "X process" / "processo X" (ex: "Haber-Bosch process")
    if entity and len(entity) > 30:
        m = re.match(r"^(.+?\s+(?:process|processo))(?:\s+.+)?$", entity, re.IGNORECASE)
        if m:
            entity = m.group(1).strip()
    if not entity:
        entity = "unknown"

    return parameter.strip(), entity.strip()


def _extract_unit_hint(text: str) -> Optional[str]:
    """Detecta sugestão de unidade (%, percent)."""
    for pat, hint in UNIT_PATTERNS:
        if pat.search(text):
            return hint
    return None


def _build_keywords(parameter: str, entity: str) -> List[str]:
    """Monta lista de keywords para busca a partir de parameter e entity."""
    keywords = []
    for part in (parameter, entity):
        # Quebrar por espaços e hífens, manter termos significativos
        for token in re.split(r"[\s\-]+", part):
            token = token.strip()
            if len(token) >= 2 and token.lower() not in ("do", "da", "de", "of", "the", "em", "com"):
                keywords.append(token)
    return list(dict.fromkeys(keywords))  # sem duplicatas, ordem preservada


def parse(user_query: str) -> QuerySpec:
    """
    Converte a string do usuário em QuerySpec.

    Regras:
    - Sempre preenche parameter e entity (usa "unknown" se não detectar).
    - unit_hint preenchido apenas se a query mencionar % ou percentual.
    - keywords derivados de parameter e entity para uso na busca.
    """
    if not user_query or not user_query.strip():
        return QuerySpec(
            parameter="unknown",
            entity="unknown",
            unit_hint=None,
            keywords=[],
        )

    text = user_query.strip()
    parameter, entity = _extract_parameter_and_entity(text)
    unit_hint = _extract_unit_hint(text)
    keywords = _build_keywords(parameter, entity)

    return QuerySpec(
        parameter=parameter,
        entity=entity,
        unit_hint=unit_hint,
        keywords=keywords,
    )
