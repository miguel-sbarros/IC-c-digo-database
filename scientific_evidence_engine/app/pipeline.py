"""
Pipeline principal: query → resposta (template, sem LLM writer na Etapa 11).

Fluxo: query_understanding → literature_retrieval → pdf_store (opcional) →
document_processing (extract + chunk) → evidence_retrieval → pick_quote + cleaning →
select_final_evidence → template answer → CanonicalOutput.
"""
import json
from pathlib import Path
from typing import List, Optional

from app import config as app_config
from app.evidence.cleaning import minimal_clean
from app.evidence.conflict import detect_conflicts
from app.evidence.numeric import extract_candidates
from app.evidence.selection import select_final_evidence
from app.evidence.selector import pick_quote
from app.synthesis.writer import synthesize_answer
from app.models import (
    CanonicalOutput,
    Chunk,
    EvidenceItem,
    PaperMetadata,
    QuerySpec,
)
from app.processing.chunker import chunk_text
from app.processing.pdf_extract import extract_text
from app.query.parser import parse
from app.rag.retrieve import retrieve
from app.retrieval.elsevier import search_scopus
from app.storage.pdf_store import (
    ensure_dirs,
    sanitize_doi_for_filename,
)


def _template_answer(evidence: List[EvidenceItem]) -> str:
    """Resposta por template (sem LLM): valores das evidências ou mensagem de ausência."""
    if not evidence:
        return "Não foi encontrada evidência numérica explícita nos PDFs recuperados."
    values = [e.value for e in evidence]
    if len(values) == 1:
        return f"Os estudos indicam {values[0]}."
    return f"Os estudos indicam {values[0]} e {values[1]}."


def _chunks_from_papers(
    papers: List[PaperMetadata],
    pdf_dir: Path,
) -> List[Chunk]:
    """Para cada paper com PDF em pdf_dir: extrai texto, chunka, retorna lista de Chunk."""
    all_chunks = []
    for paper in papers:
        if not paper.doi or not paper.doi.strip():
            continue
        base = sanitize_doi_for_filename(paper.doi)
        fname = base + ".pdf" if not base.endswith(".pdf") else base
        pdf_path = pdf_dir / fname
        if not pdf_path.exists():
            continue
        text = extract_text(pdf_path)
        if not text.strip():
            continue
        chunks = chunk_text(
            text,
            doi=paper.doi,
            authors=paper.authors,
            year=paper.year,
        )
        all_chunks.extend(chunks)
    return all_chunks


def run_pipeline(
    query: str,
    top_papers: int = 8,
    top_chunks: int = 40,
    pdf_dir: Optional[Path] = None,
    metadata_path: Optional[Path] = None,
    api_key_elsevier: Optional[str] = None,
    skip_download: bool = False,
) -> CanonicalOutput:
    """
    Executa o pipeline: query → CanonicalOutput (answer + evidence, sem conflitos na V1).

    skip_download=True: não chama Scopus nem baixa PDFs; usa apenas PDFs já em pdf_dir
    e papers em metadata_path (JSONL). Se metadata_path existir, carrega papers de lá;
    senão, precisa de papers de search_scopus (skip_download=False).
    """
    pdf_dir = Path(pdf_dir) if pdf_dir else app_config.PDF_DIR
    metadata_dir = app_config.METADATA_DIR
    meta_file = Path(metadata_path) if metadata_path else (metadata_dir / "papers.jsonl")
    ensure_dirs(pdf_dir, metadata_dir)

    spec = parse(query)
    papers = []

    if not skip_download:
        key = (api_key_elsevier or app_config.ELSEVIER_API_KEY or "").strip()
        if key:
            papers = search_scopus(spec, api_key=key, count=top_papers)
            if papers:
                from app.storage.pdf_store import download_and_store
                download_and_store(papers, pdf_dir, meta_file, key)

    if not papers and meta_file.exists():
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

    if not papers:
        return CanonicalOutput(
            answer=_template_answer([]),
            evidence=[],
            conflicts=[],
        )

    all_chunks = _chunks_from_papers(papers, pdf_dir)
    if not all_chunks:
        return CanonicalOutput(
            answer=_template_answer([]),
            evidence=[],
            conflicts=[],
        )

    retrieved = retrieve(spec, all_chunks, top_k=top_chunks)
    evidence_candidates = []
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

    evidence = select_final_evidence(evidence_candidates, max_items=app_config.MAX_EVIDENCE_ITEMS)
    conflicts = detect_conflicts(evidence)
    api_key = (getattr(app_config, "OPENAI_API_KEY", "") or "").strip()
    if evidence and api_key:
        llm_result = synthesize_answer(query, evidence, conflicts, api_key=api_key)
        if llm_result is not None:
            return llm_result
    answer = _template_answer(evidence)
    return CanonicalOutput(answer=answer, evidence=evidence, conflicts=conflicts)
