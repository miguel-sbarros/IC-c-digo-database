"""
PDF store (cache local): baixar PDF por DOI e guardar metadados em JSONL.

Spec §8: salvar em ./data/pdfs/<doi_sanitizado>.pdf;
se já existe, não baixar de novo; metadados em ./data/metadata/papers.jsonl (um JSON por linha).
"""
import json
import os
import re
from pathlib import Path
from typing import Optional

import requests

from app.models import PaperMetadata


ELSEVIER_ARTICLE_URL = "https://api.elsevier.com/content/article/doi/{doi}"


def sanitize_doi_for_filename(doi: str) -> str:
    """Converte DOI em nome de arquivo seguro (sem / e caracteres inválidos). Retorna base sem .pdf."""
    if not doi or not doi.strip():
        return "unknown"
    s = doi.strip()
    s = re.sub(r"[/\\:*?\"<>|]", "_", s)
    s = re.sub(r"\s+", "_", s)
    s = s.strip("._") or "unknown"
    return s


def ensure_dirs(pdf_dir: Path, metadata_dir: Path) -> None:
    """Cria data/pdfs e data/metadata se não existirem."""
    pdf_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)


def append_metadata_line(paper: PaperMetadata, metadata_path: Path) -> None:
    """Append uma linha JSON (metadados do paper) em papers.jsonl."""
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(paper.dict(), ensure_ascii=False) + "\n"
    with open(metadata_path, "a", encoding="utf-8") as f:
        f.write(line)


def download_pdf(
    paper: PaperMetadata,
    pdf_dir: Path,
    api_key: str,
) -> Optional[Path]:
    """
    Baixa o PDF do artigo (Elsevier API) e salva em pdf_dir/<doi_sanitizado>.pdf.

    Se o arquivo já existir, retorna o path sem baixar de novo.
    Se a API retornar 404/401/etc, retorna None (não levanta exceção).
    """
    if not api_key or not api_key.strip():
        return None

    base = sanitize_doi_for_filename(paper.doi)
    fname = base if base.endswith(".pdf") else base + ".pdf"
    path = Path(pdf_dir) / fname

    if path.exists():
        return path

    url = ELSEVIER_ARTICLE_URL.format(doi=paper.doi)
    headers = {
        "X-ELS-APIKey": api_key.strip(),
        "Accept": "application/pdf",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    params = {"view": "FULL"}

    try:
        response = requests.get(url, headers=headers, params=params, stream=True, timeout=60)
    except requests.RequestException:
        return None

    if response.status_code != 200:
        return None

    pdf_dir.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        for chunk in response.iter_content(chunk_size=1024):
            f.write(chunk)

    return path


def download_and_store(
    papers: list,
    pdf_dir: Path,
    metadata_path: Path,
    api_key: str,
) -> list:
    """
    Para cada PaperMetadata: baixa PDF (se não existir) e append metadados em papers.jsonl.

    Retorna lista de (paper, path) para os que têm PDF disponível (path pode ser None se 404).
    """
    ensure_dirs(pdf_dir, metadata_path.parent)
    results = []
    for paper in papers:
        if not isinstance(paper, PaperMetadata):
            continue
        path = download_pdf(paper, pdf_dir=pdf_dir, api_key=api_key)
        append_metadata_line(paper, metadata_path)
        results.append((paper, path))
    return results
