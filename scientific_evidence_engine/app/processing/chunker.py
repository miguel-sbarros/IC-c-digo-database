"""
Chunker: texto bruto → chunks com metadados (spec §9.2).

Regra: chunk entre ~500 e ~1200 caracteres; manter integridade de frases.
Metadados: doi, autores, ano, page (se possível), section (best-effort).
"""
import re
from typing import List, Optional

from app.models import Chunk


def _sanitize_doi_for_id(doi: str) -> str:
    """DOI para uso em chunk_id (sem / e caracteres inválidos)."""
    if not doi or not doi.strip():
        return "unknown"
    s = re.sub(r"[/\\:*?\"<>|\s]+", "_", doi.strip())
    return s.strip("._") or "unknown"


def chunk_text(
    text: str,
    doi: str,
    authors: str,
    year: int,
    page: Optional[int] = None,
    section: Optional[str] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 200,
) -> List[Chunk]:
    """
    Segmenta texto em chunks com metadados.

    chunk_size/chunk_overlap: tamanho alvo e sobreposição (spec ~500–1200).
    Mantém integridade de frases (corta por parágrafo/frases quando possível).
    """
    if not text or not text.strip():
        return []

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        # Fallback simples: cortar por tamanho fixo
        return _chunk_simple(text, doi, authors, year, page, section, chunk_size)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " "],
    )
    parts = splitter.split_text(text.strip())
    base_id = _sanitize_doi_for_id(doi)
    page_suffix = f"_p{page}" if page is not None else "_p0"
    chunks = []
    for i, part in enumerate(parts):
        if not part.strip():
            continue
        chunk_id = f"{base_id}{page_suffix}_c{i}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                doi=doi,
                authors=authors,
                year=year,
                section=section,
                page=page,
                text=part.strip(),
            )
        )
    return chunks


def _chunk_simple(
    text: str,
    doi: str,
    authors: str,
    year: int,
    page: Optional[int],
    section: Optional[str],
    chunk_size: int,
) -> List[Chunk]:
    """Fallback sem langchain: corta por chunk_size respeitando \n quando possível."""
    text = text.strip()
    if not text:
        return []
    base_id = _sanitize_doi_for_id(doi)
    page_suffix = f"_p{page}" if page is not None else "_p0"
    parts = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Tentar cortar em \n ou . 
            for sep in ["\n\n", "\n", ". "]:
                last = text.rfind(sep, start, end + 1)
                if last > start:
                    end = last + len(sep)
                    break
        parts.append(text[start:end].strip())
        start = end
    chunks = []
    for i, part in enumerate(parts):
        if not part:
            continue
        chunk_id = f"{base_id}{page_suffix}_c{i}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                doi=doi,
                authors=authors,
                year=year,
                section=section,
                page=page,
                text=part,
            )
        )
    return chunks
