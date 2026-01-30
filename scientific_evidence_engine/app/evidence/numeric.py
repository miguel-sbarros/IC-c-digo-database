"""
Detector numérico: detecta percentuais e intervalos em texto (spec §11.2).

Detectar: percentuais (ex: 97%, 97.5%);
intervalos 97–98%, 97-98%, between 97 and 98%.
Extrair o(s) valores como strings.
"""
import re
from typing import List


# Percentual simples: 97%, 97.5%, 97 %
_PERCENT = re.compile(r"\d+(?:\.\d+)?\s?%")

# Intervalo com hífen ou en-dash: 97-98%, 97–98%, 97.5 - 98.5%
_INTERVAL_HYPHEN = re.compile(r"\d+(?:\.\d+)?\s*[–\-]\s*\d+(?:\.\d+)?\s?%")

# Between X and Y%
_BETWEEN = re.compile(r"between\s+(\d+(?:\.\d+)?)\s+and\s+(\d+(?:\.\d+)?)\s?%", re.IGNORECASE)

# From X to Y%
_FROM_TO = re.compile(r"from\s+(\d+(?:\.\d+)?)\s+to\s+(\d+(?:\.\d+)?)\s?%", re.IGNORECASE)


def extract_candidates(text: str) -> List[str]:
    """
    Extrai valores numéricos explícitos (percentuais e intervalos) do texto.

    Retorna lista de strings como "97%", "97–98%", "95-96%", "between 95 and 96%".
    Ordem: conforme aparecem no texto; sem duplicatas desnecessárias.
    """
    if not text or not text.strip():
        return []

    text = text.strip()
    seen = set()
    result = []

    # Intervalos "between X and Y%" e "from X to Y%" primeiro (para não contar só o % simples)
    for m in _BETWEEN.finditer(text):
        val = f"{m.group(1)}–{m.group(2)}%"
        if val not in seen:
            seen.add(val)
            result.append(val)
    for m in _FROM_TO.finditer(text):
        val = f"{m.group(1)}–{m.group(2)}%"
        if val not in seen:
            seen.add(val)
            result.append(val)

    # Intervalo com hífen/en-dash: 97-98%, 97–98%
    for m in _INTERVAL_HYPHEN.finditer(text):
        val = m.group(0).strip()
        if val not in seen:
            seen.add(val)
            result.append(val)

    # Percentual simples: 97%, 97.5%
    for m in _PERCENT.finditer(text):
        val = m.group(0).strip()
        # Evitar duplicar se já entrou como parte de intervalo
        if val not in seen:
            # Não adicionar se for só a parte final de um intervalo já capturado
            skip = False
            for s in seen:
                if val in s and s != val:
                    skip = True
                    break
            if not skip:
                seen.add(val)
                result.append(val)

    return result
