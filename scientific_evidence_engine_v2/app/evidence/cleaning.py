"""
Limpeza minima do quote.

V2: correcao de hifenizacao de fim de linha, caracteres unicode problematicos,
e normalizacao de espacos.
"""
import re
import unicodedata


def minimal_clean(quote: str) -> str:
    """
    Limpeza minima: normaliza espacos, corrige hifenizacao de quebra de linha,
    e substitui caracteres unicode problematicos.
    """
    if not quote or not isinstance(quote, str):
        return ""
    s = quote.strip()

    # Corrigir hifenizacao de fim de linha (ex: "effi-\nciency" -> "efficiency")
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)

    # Normalizar quebras de linha
    s = re.sub(r"\n+", " ", s)

    # Normalizar espacos multiplos
    s = re.sub(r"\s+", " ", s)

    # Substituir en-dash/em-dash por hifen normal em intervalos
    s = s.replace("\u2013", "-")  # en-dash
    s = s.replace("\u2014", "-")  # em-dash

    # Normalizar aspas
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2018", "'").replace("\u2019", "'")

    # Remover caracteres de controle (exceto espaco)
    s = "".join(ch for ch in s if unicodedata.category(ch)[0] != "C" or ch == " ")

    return s.strip()
