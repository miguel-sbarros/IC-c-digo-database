"""
Pipeline principal: query -> resposta.

V2: logging em cada etapa, extracao por pagina (com secao), callbacks de progresso,
e orquestracao melhorada com metricas.
"""
import json
import logging
import time
from pathlib import Path
from typing import Callable, List, Optional

from app import config as app_config
from app.evidence.cleaning import minimal_clean
from app.evidence.conflict import detect_conflicts
from app.evidence.numeric import extract_candidates
from app.evidence.selection import select_final_evidence
from app.evidence.selector import pick_quote
from app.models import (
    CanonicalOutput,
    Chunk,
    EvidenceItem,
    PaperMetadata,
    QuerySpec,
)
from app.processing.chunker import chunk_pages, chunk_text
from app.processing.pdf_extract import extract_pages, extract_text
from app.query.parser import parse
from app.rag.retrieve import retrieve
from app.retrieval.elsevier import search_scopus
from app.storage.pdf_store import (
    download_and_store,
    ensure_dirs,
    sanitize_doi_for_filename,
)
from app.synthesis.writer import synthesize_answer

logger = logging.getLogger(__name__)

# Tipo para callback de progresso: (etapa, mensagem)
ProgressCallback = Optional[Callable[[str, str], None]]


def _template_answer(evidence: List[EvidenceItem], language: str = "pt") -> str:
    """Resposta por template (sem LLM)."""
    if not evidence:
        if language == "pt":
            return "Nao foi encontrada evidencia numerica explicita nos PDFs recuperados."
        return "No explicit numerical evidence found in the retrieved PDFs."

    values = [e.value for e in evidence if e.value]
    if not values:
        if language == "pt":
            return "Evidencias encontradas, porem sem valores numericos explicitos."
        return "Evidence found, but without explicit numerical values."

    if language == "pt":
        if len(values) == 1:
            return f"Os estudos indicam {values[0]} ({evidence[0].authors}, {evidence[0].year})."
        parts = [f"{v} ({e.authors}, {e.year})" for v, e in zip(values, evidence)]
        return "Os estudos indicam: " + "; ".join(parts) + "."
    else:
        if len(values) == 1:
            return f"Studies indicate {values[0]} ({evidence[0].authors}, {evidence[0].year})."
        parts = [f"{v} ({e.authors}, {e.year})" for v, e in zip(values, evidence)]
        return "Studies indicate: " + "; ".join(parts) + "."


def _chunks_from_papers(
    papers: List[PaperMetadata],
    pdf_dir: Path,
    chunk_size: int,
    chunk_overlap: int,
    progress: ProgressCallback = None,
) -> List[Chunk]:
    """Para cada paper com PDF: extrai texto por pagina, chunka com secao."""
    all_chunks: list[Chunk] = []
    processed = 0

    for paper in papers:
        if not paper.doi or not paper.doi.strip():
            continue
        base = sanitize_doi_for_filename(paper.doi)
        fname = base + ".pdf" if not base.endswith(".pdf") else base
        pdf_path = pdf_dir / fname
        if not pdf_path.exists():
            continue

        # V2: extracao por pagina com deteccao de secao
        pages = extract_pages(pdf_path)
        if pages:
            chunks = chunk_pages(
                pages, doi=paper.doi, authors=paper.authors, year=paper.year,
                chunk_size=chunk_size, chunk_overlap=chunk_overlap,
            )
        else:
            # Fallback: extracao simples
            text = extract_text(pdf_path)
            if not text.strip():
                continue
            chunks = chunk_text(
                text, doi=paper.doi, authors=paper.authors, year=paper.year,
                chunk_size=chunk_size, chunk_overlap=chunk_overlap,
            )

        all_chunks.extend(chunks)
        processed += 1
        if progress:
            progress("processing", f"Processado {processed}/{len(papers)} PDFs ({len(all_chunks)} chunks)")

    logger.info("Chunks gerados: %d (de %d PDFs)", len(all_chunks), processed)
    return all_chunks


def run_pipeline(
    query: str,
    top_papers: int | None = None,
    top_chunks: int | None = None,
    pdf_dir: Path | None = None,
    metadata_path: Path | None = None,
    api_key_elsevier: str | None = None,
    skip_download: bool = False,
    progress: ProgressCallback = None,
) -> CanonicalOutput:
    """
    Executa o pipeline completo: query -> CanonicalOutput.

    V2: logging, progresso, extracao por pagina, mais evidencias,
    e metricas de tempo por etapa.
    """
    t0 = time.time()
    top_papers = top_papers or app_config.TOP_PAPERS_DEFAULT
    top_chunks = top_chunks or app_config.TOP_CHUNKS_DEFAULT
    pdf_dir = Path(pdf_dir) if pdf_dir else app_config.PDF_DIR
    metadata_dir = app_config.METADATA_DIR
    meta_file = Path(metadata_path) if metadata_path else (metadata_dir / "papers.jsonl")
    ensure_dirs(pdf_dir, metadata_dir)

    # --- Etapa 1: Query Understanding ---
    if progress:
        progress("parsing", "Analisando pergunta...")
    spec = parse(query)
    logger.info("Etapa 1 - Query: param=%s entity=%s", spec.parameter, spec.entity)

    # --- Etapa 2: Literature Retrieval ---
    papers: list[PaperMetadata] = []
    if not skip_download:
        if progress:
            progress("searching", "Buscando artigos na Scopus...")
        key = (api_key_elsevier or app_config.ELSEVIER_API_KEY or "").strip()
        if key:
            papers = search_scopus(spec, api_key=key, count=top_papers)
            if papers:
                if progress:
                    progress("downloading", f"Baixando {len(papers)} PDFs...")
                download_and_store(papers, pdf_dir, meta_file, key)
            logger.info("Etapa 2 - Scopus: %d artigos encontrados", len(papers))
        else:
            logger.warning("Etapa 2 - Sem ELSEVIER_API_KEY, pulando busca Scopus.")

    # --- Carregar do cache se necessario ---
    if not papers and meta_file.exists():
        if progress:
            progress("loading", "Carregando metadados do cache...")
        with open(meta_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    papers.append(PaperMetadata(**d))
                except Exception:
                    pass
        # Deduplicar por DOI
        seen: set[str] = set()
        unique: list[PaperMetadata] = []
        for p in papers:
            if p.doi not in seen:
                seen.add(p.doi)
                unique.append(p)
        papers = unique
        logger.info("Cache: %d artigos carregados", len(papers))

    if not papers:
        logger.warning("Nenhum artigo disponivel. Retornando resposta vazia.")
        return CanonicalOutput(
            answer=_template_answer([], spec.language),
            evidence=[],
            conflicts=[],
        )

    # --- Etapa 3: Document Processing ---
    if progress:
        progress("processing", f"Processando {len(papers)} PDFs...")
    all_chunks = _chunks_from_papers(
        papers, pdf_dir,
        chunk_size=app_config.CHUNK_SIZE,
        chunk_overlap=app_config.CHUNK_OVERLAP,
        progress=progress,
    )
    if not all_chunks:
        logger.warning("Nenhum chunk gerado dos PDFs.")
        return CanonicalOutput(
            answer=_template_answer([], spec.language),
            evidence=[],
            conflicts=[],
        )

    # --- Etapa 4: Evidence Retrieval ---
    if progress:
        progress("retrieving", "Recuperando evidencias relevantes...")
    retrieved = retrieve(spec, all_chunks, top_k=top_chunks)
    logger.info("Etapa 4 - Retrieval: %d chunks relevantes", len(retrieved))

    # --- Etapa 5: Evidence Extraction ---
    if progress:
        progress("extracting", "Extraindo evidencias dos trechos...")
    evidence_candidates: list[EvidenceItem] = []
    for chunk in retrieved:
        quote = pick_quote(chunk, spec)
        if not quote:
            continue
        vals = extract_candidates(quote)
        value = vals[0] if vals else ""
        evidence_candidates.append(
            EvidenceItem(
                quote=minimal_clean(quote),
                doi=chunk.doi,
                authors=chunk.authors,
                year=chunk.year,
                value=value,
            )
        )

    # --- Etapa 6: Final Selection ---
    evidence = select_final_evidence(
        evidence_candidates, max_items=app_config.MAX_EVIDENCE_ITEMS
    )
    logger.info("Etapa 6 - Selecao final: %d evidencias", len(evidence))

    # --- Etapa 7: Conflict Detection ---
    conflicts = detect_conflicts(evidence)

    # --- Etapa 8: Answer Synthesis ---
    if progress:
        progress("synthesizing", "Gerando resposta...")
    api_key = (getattr(app_config, "OPENAI_API_KEY", "") or "").strip()
    if evidence and api_key:
        llm_result = synthesize_answer(
            query, evidence, conflicts,
            api_key=api_key,
            language=spec.language,
        )
        if llm_result is not None:
            elapsed = time.time() - t0
            logger.info("Pipeline concluido em %.1fs (LLM)", elapsed)
            if progress:
                progress("done", f"Concluido em {elapsed:.1f}s")
            return llm_result

    answer = _template_answer(evidence, spec.language)
    elapsed = time.time() - t0
    logger.info("Pipeline concluido em %.1fs (template)", elapsed)
    if progress:
        progress("done", f"Concluido em {elapsed:.1f}s")
    return CanonicalOutput(answer=answer, evidence=evidence, conflicts=conflicts)
