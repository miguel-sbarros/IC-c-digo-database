"""
Seleção de quote: janela mínima (1–3 frases) com entidade + parâmetro + número (spec §11.2).

Se não for possível montar 1–3 frases com os 3 itens, descartar (retornar None).
"""
import re
from typing import List, Optional

from app.evidence.numeric import extract_candidates
from app.models import Chunk, QuerySpec
from app.rag.retrieve import _entity_match, _parameter_match


def _split_sentences(text: str) -> List[str]:
    """Divide texto em frases (quebra em . ! ? seguido de espaço)."""
    if not text or not text.strip():
        return []
    text = text.strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def pick_quote(chunk: Chunk, spec: QuerySpec) -> Optional[str]:
    """
    Seleciona a menor janela (1–3 frases) que contenha entidade, parâmetro e número.

    Retorna a string da janela ou None se não for possível montar.
    """
    if not chunk or not chunk.text or not chunk.text.strip():
        return None
    text = chunk.text.strip()
    if not _entity_match(spec, text):
        return None
    if not _parameter_match(spec, text):
        return None
    if not extract_candidates(text):
        return None
    sentences = _split_sentences(text)
    if not sentences:
        return None
    for window_size in range(1, min(4, len(sentences) + 1)):
        for i in range(len(sentences) - window_size + 1):
            window = sentences[i : i + window_size]
            window_text = " ".join(window)
            if not _entity_match(spec, window_text):
                continue
            if not _parameter_match(spec, window_text):
                continue
            if not extract_candidates(window_text):
                continue
            return " ".join(window)
    return None
