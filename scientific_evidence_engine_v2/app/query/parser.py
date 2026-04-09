"""
Query understanding: string do usuario -> QuerySpec.

V2: parser robusto com suporte a multiplos formatos de query,
deteccao de idioma (pt/en), vocabulario expandido de parametros e unidades,
e fallback inteligente baseado em keywords do dominio.
"""
import logging
import re
from typing import List, Optional, Tuple

from app.models import QuerySpec

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Vocabulario de dominio (parametros comuns em engenharia quimica)
# ---------------------------------------------------------------------------
KNOWN_PARAMETERS = {
    # ingles -> forma canonica
    "efficiency": "efficiency",
    "conversion": "conversion",
    "selectivity": "selectivity",
    "yield": "yield",
    "temperature": "temperature",
    "pressure": "pressure",
    "concentration": "concentration",
    "flow rate": "flow rate",
    "flowrate": "flow rate",
    "catalyst": "catalyst",
    "activation energy": "activation energy",
    "reaction rate": "reaction rate",
    "heat transfer": "heat transfer",
    "mass transfer": "mass transfer",
    "viscosity": "viscosity",
    "density": "density",
    "solubility": "solubility",
    "ph": "pH",
    "purity": "purity",
    "recovery": "recovery",
    "throughput": "throughput",
    "capacity": "capacity",
    "power consumption": "power consumption",
    "energy consumption": "energy consumption",
    # portugues -> forma canonica
    "eficiencia": "efficiency",
    "eficiência": "efficiency",
    "conversao": "conversion",
    "conversão": "conversion",
    "seletividade": "selectivity",
    "rendimento": "yield",
    "temperatura": "temperature",
    "pressao": "pressure",
    "pressão": "pressure",
    "concentracao": "concentration",
    "concentração": "concentration",
    "vazao": "flow rate",
    "vazão": "flow rate",
    "catalisador": "catalyst",
    "energia de ativacao": "activation energy",
    "energia de ativação": "activation energy",
    "taxa de reacao": "reaction rate",
    "taxa de reação": "reaction rate",
    "viscosidade": "viscosity",
    "densidade": "density",
    "solubilidade": "solubility",
    "pureza": "purity",
    "recuperacao": "recovery",
    "recuperação": "recovery",
    "capacidade": "capacity",
    "consumo de energia": "energy consumption",
}

# ---------------------------------------------------------------------------
# Unidades reconhecidas
# ---------------------------------------------------------------------------
UNIT_PATTERNS = [
    (re.compile(r"%|percent|percentual|em\s*%", re.IGNORECASE), "%"),
    (re.compile(r"\b(?:°C|celsius|graus?\s*celsius)\b", re.IGNORECASE), "°C"),
    (re.compile(r"\bkelvin\b|\bK\b(?!\w)", re.IGNORECASE), "K"),
    (re.compile(r"\b(?:bar|bares?)\b", re.IGNORECASE), "bar"),
    (re.compile(r"\b(?:atm|atmosferas?)\b", re.IGNORECASE), "atm"),
    (re.compile(r"\bMPa\b", re.IGNORECASE), "MPa"),
    (re.compile(r"\bkPa\b", re.IGNORECASE), "kPa"),
    (re.compile(r"\b(?:mol/[Ll]|molar)\b", re.IGNORECASE), "mol/L"),
    (re.compile(r"\b(?:kg/h|kg/hr)\b", re.IGNORECASE), "kg/h"),
    (re.compile(r"\b(?:g/[Ll]|g/ml)\b", re.IGNORECASE), "g/L"),
    (re.compile(r"\b(?:ppm)\b", re.IGNORECASE), "ppm"),
    (re.compile(r"\b(?:ppb)\b", re.IGNORECASE), "ppb"),
    (re.compile(r"\b(?:kJ|kJ/mol)\b", re.IGNORECASE), "kJ/mol"),
    (re.compile(r"\b(?:W|kW|MW)\b", re.IGNORECASE), "W"),
]

# Stopwords para limpeza
STOPWORDS = {
    "me", "dê", "de", "do", "da", "dos", "das", "o", "a", "os", "as",
    "um", "uma", "uns", "umas", "e", "ou", "em", "no", "na", "nos", "nas",
    "com", "para", "por", "que", "qual", "quais", "como", "se", "este",
    "esta", "esse", "essa", "the", "of", "and", "or", "in", "on", "at",
    "to", "for", "is", "are", "was", "were", "be", "been", "have", "has",
    "had", "do", "does", "did", "will", "would", "could", "should", "may",
    "might", "shall", "can", "it", "its", "this", "that", "these", "those",
    "what", "which", "who", "whom", "how", "where", "when", "why",
    "according", "acordo", "referências", "referencias", "references",
    "give", "tell", "show", "find", "get", "diga",
}


def _detect_language(text: str) -> str:
    """Detecta idioma da query (pt ou en) por heuristica."""
    pt_markers = [
        "parâmetro", "parametro", "processo", "eficiência", "eficiencia",
        "conversão", "conversao", "pressão", "pressao", "temperatura",
        "de acordo", "referências", "referencias", "qual", "quais",
        "dê", "diga", "mostre",
    ]
    lower = text.lower()
    pt_count = sum(1 for m in pt_markers if m in lower)
    return "pt" if pt_count >= 2 else "en"


def _extract_parameter_and_entity(text: str) -> Tuple[str, str]:
    """Extrai parameter e entity da query com multiplas estrategias."""
    text = text.strip()
    if not text:
        return "unknown", "unknown"

    parameter = ""
    entity = ""

    # --- Estrategia 1: padrao explicito "parametro X of the Y process" ---
    m = re.search(
        r"(?:parâmetro|parametro|parameter)\s+"
        r"([\w\s]+?)\s+(?:of\s+the|do|da|dos|das)\s+"
        r"([\w\s\-]+?)(?:\s+(?:process|processo))?"
        r"(?:\s+de\s+acordo|\s+according|\s*$)",
        text,
        re.IGNORECASE,
    )
    if m:
        parameter = m.group(1).strip()
        raw_entity = m.group(2).strip()
        if not re.search(r"process|processo", raw_entity, re.IGNORECASE):
            raw_entity += " process"
        entity = raw_entity
        return _clean_param(parameter), _clean_entity(entity)

    # --- Estrategia 2: "X of the Y" / "X do Y" generico ---
    m = re.search(
        r"(?:parâmetro|parametro|parameter)\s+([\w\s]+?)\s+"
        r"(?:of\s+the|do|da)\s+([\w\s\-]+)",
        text,
        re.IGNORECASE,
    )
    if m:
        parameter = m.group(1).strip()
        entity = m.group(2).strip()

    # --- Estrategia 3: vocabulario de dominio ---
    if not parameter:
        lower = text.lower()
        for term, canonical in sorted(KNOWN_PARAMETERS.items(), key=lambda x: -len(x[0])):
            if term in lower:
                parameter = canonical
                break

    # --- Estrategia 4: detectar entidade por padroes de nome de processo ---
    if not entity:
        process_patterns = [
            re.compile(r"([\w\-]+(?:\s+[\w\-]+)?)\s+(?:process|processo)", re.IGNORECASE),
            re.compile(r"(?:process|processo)\s+([\w\-]+(?:\s+[\w\-]+)?)", re.IGNORECASE),
            re.compile(r"([\w\-]+(?:\s+[\w\-]+)?)\s+(?:reaction|reação|reacao|reactor|reator|synthesis|síntese|sintese)", re.IGNORECASE),
        ]
        for pat in process_patterns:
            m = pat.search(text)
            if m:
                candidate = m.group(1).strip()
                if len(candidate) > 2 and candidate.lower() not in STOPWORDS:
                    entity = candidate + " process"
                    break

    # --- Estrategia 5: termos conhecidos como entidade ---
    if not entity:
        known_entities = [
            "Haber-Bosch", "Fischer-Tropsch", "Claus", "Ostwald", "Contact",
            "Solvay", "Frasch", "Bayer", "Hall-Heroult", "Bessemer",
            "ammonia", "amônia", "methanol", "metanol", "ethanol", "etanol",
            "sulfuric acid", "ácido sulfúrico", "nitric acid", "ácido nítrico",
        ]
        lower = text.lower()
        for name in known_entities:
            if name.lower() in lower:
                entity = name if "process" in lower else name + " process"
                break

    # --- Fallback: primeiro parametro do vocabulario encontrado no texto ---
    if not parameter:
        parameter = "unknown"
    if not entity:
        entity = "unknown"

    return _clean_param(parameter), _clean_entity(entity)


def _clean_param(param: str) -> str:
    """Limpa e normaliza o parametro extraido."""
    param = param.strip()
    param = re.sub(r"\s+", " ", param)
    # Remover stopwords do inicio/fim
    words = param.split()
    words = [w for w in words if w.lower() not in STOPWORDS]
    return " ".join(words).strip() or "unknown"


def _clean_entity(entity: str) -> str:
    """Limpa e normaliza a entidade extraida."""
    entity = entity.strip()
    entity = re.sub(r"\s+de\s+acordo\s+com\s+referências?\s*$", "", entity, flags=re.IGNORECASE)
    entity = re.sub(r"\s+according\s+to\s+references?\s*$", "", entity, flags=re.IGNORECASE)
    entity = re.sub(r"\s+", " ", entity)
    # Truncar se muito longo (manter ate "process")
    if len(entity) > 50:
        m = re.match(r"^(.+?\s+(?:process|processo))(?:\s+.+)?$", entity, re.IGNORECASE)
        if m:
            entity = m.group(1).strip()
    return entity.strip() or "unknown"


def _extract_unit_hint(text: str) -> Optional[str]:
    """Detecta sugestao de unidade."""
    for pat, hint in UNIT_PATTERNS:
        if pat.search(text):
            return hint
    return None


def _build_keywords(parameter: str, entity: str, text: str) -> List[str]:
    """Monta lista de keywords para busca, incluindo sinonimos do vocabulario."""
    keywords: list[str] = []

    # Tokens do parametro e entidade
    for part in (parameter, entity):
        for token in re.split(r"[\s\-]+", part):
            token = token.strip()
            if len(token) >= 3 and token.lower() not in STOPWORDS:
                keywords.append(token)

    # Sinonimos do vocabulario de dominio
    param_lower = parameter.lower()
    for term, canonical in KNOWN_PARAMETERS.items():
        if canonical == param_lower or term == param_lower:
            # Adicionar tanto o termo original quanto o canonico
            for t in (term, canonical):
                if t not in [k.lower() for k in keywords]:
                    keywords.append(t)

    # Palavras significativas da query original (>= 4 chars, nao-stopword)
    for token in re.split(r"[\s,;]+", text):
        token = token.strip(".,;:!?()[]\"'")
        if len(token) >= 4 and token.lower() not in STOPWORDS and token not in keywords:
            keywords.append(token)

    # Deduplicar preservando ordem
    seen: set[str] = set()
    result: list[str] = []
    for k in keywords:
        kl = k.lower()
        if kl not in seen:
            seen.add(kl)
            result.append(k)
    return result


def parse(user_query: str) -> QuerySpec:
    """
    Converte a string do usuario em QuerySpec.

    V2: suporte a mais formatos de query, deteccao de idioma,
    vocabulario expandido de parametros e unidades.
    """
    if not user_query or not user_query.strip():
        return QuerySpec(
            parameter="unknown",
            entity="unknown",
            unit_hint=None,
            keywords=[],
            language="en",
        )

    text = user_query.strip()
    language = _detect_language(text)
    parameter, entity = _extract_parameter_and_entity(text)
    unit_hint = _extract_unit_hint(text)
    keywords = _build_keywords(parameter, entity, text)

    spec = QuerySpec(
        parameter=parameter,
        entity=entity,
        unit_hint=unit_hint,
        keywords=keywords,
        language=language,
    )
    logger.info("QuerySpec: param=%s entity=%s unit=%s lang=%s kw=%s",
                parameter, entity, unit_hint, language, keywords[:5])
    return spec
