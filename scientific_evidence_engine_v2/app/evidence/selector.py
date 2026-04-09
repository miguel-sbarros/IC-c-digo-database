"""
Selecao de quote: janela minima (1-3 frases) com entidade + parametro + numero.

V2: melhor split de frases (respeita abreviacoes e numeros decimais),
fallback para janela de 4-5 frases se 1-3 nao satisfazer.
"""
import re
from typing import List, Optional

from app.evidence.numeric import extract_candidates
from app.models import Chunk, QuerySpec
from app.rag.retrieve import entity_match, parameter_match


def _split_sentences(text: str) -> List[str]:
    """
    Divide texto em frases, respeitando abreviacoes comuns e numeros decimais.
    Ex: "Fig. 1 shows 97.5% efficiency." -> nao quebra em "Fig."
    """
    if not text or not text.strip():
        return []
    text = text.strip()
    # Proteger abreviacoes comuns
    protected = text
    abbrevs = ["Fig.", "fig.", "et al.", "e.g.", "i.e.", "vs.", "Dr.", "Mr.", "Mrs.",
               "Prof.", "Jr.", "Sr.", "Ltd.", "Inc.", "Vol.", "vol.", "No.", "no.",
               "Eq.", "eq.", "Ref.", "ref.", "Sect.", "sect.", "Tab.", "tab."]
    for abbr in abbrevs:
        protected = protected.replace(abbr, abbr.replace(".", "\x00"))
    # Proteger numeros decimais (ex: 97.5)
    protected = re.sub(r"(\d)\.((\d))", r"\1\x00\2", protected)
    # Split em . ! ? seguido de espaco ou fim
    parts = re.split(r"(?<=[.!?])\s+", protected)
    # Restaurar pontos protegidos
    result = [p.replace("\x00", ".").strip() for p in parts if p.strip()]
    return result


def pick_quote(chunk: Chunk, spec: QuerySpec, max_window: int = 5) -> Optional[str]:
    """
    Seleciona a menor janela de frases que contenha entidade, parametro e numero.

    V2: janela expandida ate max_window frases, com fallback sem exigir entidade
    se o parametro e numero estiverem presentes.
    """
    if not chunk or not chunk.text or not chunk.text.strip():
        return None
    text = chunk.text.strip()

    # Verificacao rapida: o chunk inteiro tem os 3 elementos?
    has_entity = entity_match(spec, text)
    has_param = parameter_match(spec, text)
    has_number = bool(extract_candidates(text))

    if not has_number:
        return None
    if not has_param:
        return None

    sentences = _split_sentences(text)
    if not sentences:
        return None

    # Tentar janela com os 3 elementos
    for window_size in range(1, min(max_window + 1, len(sentences) + 1)):
        for i in range(len(sentences) - window_size + 1):
            window = sentences[i: i + window_size]
            window_text = " ".join(window)
            if not parameter_match(spec, window_text):
                continue
            if not extract_candidates(window_text):
                continue
            if entity_match(spec, window_text):
                return window_text

    # Fallback: janela com parametro + numero (sem exigir entidade)
    for window_size in range(1, min(max_window + 1, len(sentences) + 1)):
        for i in range(len(sentences) - window_size + 1):
            window = sentences[i: i + window_size]
            window_text = " ".join(window)
            if parameter_match(spec, window_text) and extract_candidates(window_text):
                return window_text

    return None
