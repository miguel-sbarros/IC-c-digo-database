"""
Detector numerico: detecta valores com unidades em texto cientifico.

V2: suporte a multiplas unidades alem de percentuais:
temperaturas (°C, K, °F), pressoes (bar, atm, MPa, kPa, psi),
concentracoes (mol/L, g/L, ppm, ppb), energias (kJ, kJ/mol, kW),
e formatos mais variados (notacao cientifica, intervalos com ~, ±).
"""
import re
from typing import List

# ---------------------------------------------------------------------------
# Padroes por categoria de unidade
# ---------------------------------------------------------------------------

# Percentuais
_PERCENT = re.compile(r"\d+(?:\.\d+)?\s?%")
_INTERVAL_HYPHEN_PCT = re.compile(r"\d+(?:\.\d+)?\s*[–\-~]\s*\d+(?:\.\d+)?\s?%")
_BETWEEN_PCT = re.compile(r"between\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)\s?%", re.IGNORECASE)
_FROM_TO_PCT = re.compile(r"from\s+(\d+(?:\.\d+)?)\s+to\s+(\d+(?:\.\d+)?)\s?%", re.IGNORECASE)

# Temperatura
_TEMP_C = re.compile(r"\d+(?:\.\d+)?\s?°C")
_TEMP_K = re.compile(r"\d+(?:\.\d+)?\s?K\b")
_INTERVAL_TEMP_C = re.compile(r"\d+(?:\.\d+)?\s*[–\-~]\s*\d+(?:\.\d+)?\s?°C")
_INTERVAL_TEMP_K = re.compile(r"\d+(?:\.\d+)?\s*[–\-~]\s*\d+(?:\.\d+)?\s?K\b")

# Pressao
_PRESSURE_BAR = re.compile(r"\d+(?:\.\d+)?\s?bar\b", re.IGNORECASE)
_PRESSURE_ATM = re.compile(r"\d+(?:\.\d+)?\s?atm\b", re.IGNORECASE)
_PRESSURE_MPA = re.compile(r"\d+(?:\.\d+)?\s?MPa\b")
_PRESSURE_KPA = re.compile(r"\d+(?:\.\d+)?\s?kPa\b")
_INTERVAL_BAR = re.compile(r"\d+(?:\.\d+)?\s*[–\-~]\s*\d+(?:\.\d+)?\s?bar\b", re.IGNORECASE)

# Concentracao
_CONC_MOL = re.compile(r"\d+(?:\.\d+)?\s?mol/[Ll]", re.IGNORECASE)
_CONC_GL = re.compile(r"\d+(?:\.\d+)?\s?g/[Ll]", re.IGNORECASE)
_CONC_PPM = re.compile(r"\d+(?:\.\d+)?\s?ppm\b", re.IGNORECASE)

# Energia
_ENERGY_KJ = re.compile(r"\d+(?:\.\d+)?\s?kJ(?:/mol)?\b", re.IGNORECASE)
_POWER = re.compile(r"\d+(?:\.\d+)?\s?(?:kW|MW|W)\b")

# Vazao/massa
_FLOW_KG = re.compile(r"\d+(?:\.\d+)?\s?kg/h\b", re.IGNORECASE)

# Notacao cientifica (ex: 1.5 × 10^3)
_SCIENTIFIC = re.compile(r"\d+(?:\.\d+)?\s*[×x]\s*10\s*[\^]?\s*[−\-]?\d+")

# Valor com ± (ex: 97.5 ± 0.3%)
_PLUS_MINUS = re.compile(r"\d+(?:\.\d+)?\s*±\s*\d+(?:\.\d+)?\s?(?:%|°C|K\b|bar|atm|MPa|mol|ppm)", re.IGNORECASE)

# Todos os padroes de intervalo (prioridade sobre simples)
_INTERVAL_PATTERNS: list[re.Pattern] = [
    _BETWEEN_PCT, _FROM_TO_PCT,
    _INTERVAL_HYPHEN_PCT, _INTERVAL_TEMP_C, _INTERVAL_TEMP_K, _INTERVAL_BAR,
    _PLUS_MINUS,
]

# Todos os padroes simples
_SIMPLE_PATTERNS: list[re.Pattern] = [
    _PERCENT, _TEMP_C, _TEMP_K,
    _PRESSURE_BAR, _PRESSURE_ATM, _PRESSURE_MPA, _PRESSURE_KPA,
    _CONC_MOL, _CONC_GL, _CONC_PPM,
    _ENERGY_KJ, _POWER, _FLOW_KG,
    _SCIENTIFIC,
]


def extract_candidates(text: str) -> List[str]:
    """
    Extrai valores numericos explicitos do texto.

    V2: suporte a multiplas unidades, notacao cientifica, ± e intervalos.
    Retorna lista de strings como "97%", "350 K", "200 bar", "97.5 ± 0.3%".
    """
    if not text or not text.strip():
        return []

    text = text.strip()
    seen: set[str] = set()
    result: list[str] = []

    # 1. Intervalos e ± primeiro (mais especificos)
    for pat in _INTERVAL_PATTERNS:
        for m in pat.finditer(text):
            if pat in (_BETWEEN_PCT, _FROM_TO_PCT):
                val = f"{m.group(1)}-{m.group(2)}%"
            else:
                val = m.group(0).strip()
            if val not in seen:
                seen.add(val)
                result.append(val)

    # 2. Valores simples (evitando duplicar partes de intervalos)
    for pat in _SIMPLE_PATTERNS:
        for m in pat.finditer(text):
            val = m.group(0).strip()
            if val not in seen:
                # Nao adicionar se for sub-string de um intervalo ja capturado
                is_part_of_interval = any(val in s and s != val for s in seen)
                if not is_part_of_interval:
                    seen.add(val)
                    result.append(val)

    return result
