"""
Chunker: texto bruto -> chunks com metadados.

V2: chunking com deteccao de secao por pagina, preservando numero de pagina,
e melhor integridade de frases.
"""
import logging
import re
from typing import List, Optional

from app.models import Chunk

logger = logging.getLogger(__name__)


def _sanitize_doi_for_id(doi: str) -> str:
    """DOI para uso em chunk_id."""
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
    chunk_size: int = 1000,
    chunk_overlap: int = 250,
) -> List[Chunk]:
    """
    Segmenta texto em chunks com metadados.

    V2: chunks maiores (1000 chars default) para melhor contexto,
    mais overlap (250) para nao perder frases nas bordas.
    """
    if not text or not text.strip():
        return []

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        return _chunk_simple(text, doi, authors, year, page, section, chunk_size)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", "; ", ", ", " "],
    )
    parts = splitter.split_text(text.strip())
    base_id = _sanitize_doi_for_id(doi)
    page_suffix = f"_p{page}" if page is not None else ""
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


def chunk_pages(
    pages: list[dict],
    doi: str,
    authors: str,
    year: int,
    chunk_size: int = 1000,
    chunk_overlap: int = 250,
) -> List[Chunk]:
    """
    V2: chunka cada pagina individualmente, preservando page e section.

    pages: lista de dicts com keys 'page', 'text', 'section' (de extract_pages).
    """
    all_chunks: list[Chunk] = []
    for page_data in pages:
        page_num = page_data.get("page")
        section = page_data.get("section")
        text = page_data.get("text", "")
        if not text.strip():
            continue
        chunks = chunk_text(
            text,
            doi=doi,
            authors=authors,
            year=year,
            page=page_num,
            section=section,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        all_chunks.extend(chunks)
    logger.debug("Gerados %d chunks para DOI %s (%d paginas)", len(all_chunks), doi[:30], len(pages))
    return all_chunks


def _chunk_simple(
    text: str,
    doi: str,
    authors: str,
    year: int,
    page: Optional[int],
    section: Optional[str],
    chunk_size: int,
) -> List[Chunk]:
    """Fallback sem langchain: corta por chunk_size respeitando frases."""
    text = text.strip()
    if not text:
        return []
    base_id = _sanitize_doi_for_id(doi)
    page_suffix = f"_p{page}" if page is not None else ""
    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            for sep in ["\n\n", "\n", ". ", "; "]:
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
