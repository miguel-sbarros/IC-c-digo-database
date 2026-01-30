"""
Limpeza mínima do quote (spec §11.2).

Remover quebras excessivas, normalizar espaços. Não reescrever.
"""
import re


def minimal_clean(quote: str) -> str:
    """
    Limpeza mínima: remove quebras excessivas e normaliza espaços.
    Não altera palavras nem números (não reescreve).
    """
    if not quote or not isinstance(quote, str):
        return ""
    s = quote.strip()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\n+", "\n", s)
    return s.strip()
