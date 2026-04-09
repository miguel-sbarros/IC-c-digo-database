"""
PDF store (cache local): baixar PDFs e guardar metadados em JSONL.

V2: downloads concorrentes (ThreadPoolExecutor), deduplicacao de metadados,
logging detalhado, e melhor tratamento de erros.
"""
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Optional

import requests

from app import config as app_config
from app.models import PaperMetadata

logger = logging.getLogger(__name__)

ELSEVIER_ARTICLE_URL = "https://api.elsevier.com/content/article/doi/{doi}"


def sanitize_doi_for_filename(doi: str) -> str:
    """Converte DOI em nome de arquivo seguro."""
    if not doi or not doi.strip():
        return "unknown"
    s = doi.strip()
    s = re.sub(r"[/\\:*?\"<>|]", "_", s)
    s = re.sub(r"\s+", "_", s)
    s = s.strip("._") or "unknown"
    return s


def ensure_dirs(*dirs: Path) -> None:
    """Cria diretorios se nao existirem."""
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def _load_existing_dois(metadata_path: Path) -> set[str]:
    """Carrega DOIs ja presentes no arquivo de metadados para evitar duplicatas."""
    dois: set[str] = set()
    if not metadata_path.exists():
        return dois
    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    doi = d.get("doi", "").strip()
                    if doi:
                        dois.add(doi)
                except (json.JSONDecodeError, KeyError):
                    pass
    except OSError:
        pass
    return dois


def append_metadata_line(paper: PaperMetadata, metadata_path: Path) -> None:
    """Append uma linha JSON (metadados do paper) em papers.jsonl."""
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(paper.model_dump(), ensure_ascii=False) + "\n"
    with open(metadata_path, "a", encoding="utf-8") as f:
        f.write(line)


def download_pdf(
    paper: PaperMetadata,
    pdf_dir: Path,
    api_key: str,
) -> Optional[Path]:
    """
    Baixa o PDF do artigo (Elsevier API) e salva em pdf_dir/<doi_sanitizado>.pdf.

    Retorna o path se sucesso, None se falha.
    """
    if not api_key or not api_key.strip():
        return None

    base = sanitize_doi_for_filename(paper.doi)
    fname = base if base.endswith(".pdf") else base + ".pdf"
    path = Path(pdf_dir) / fname

    if path.exists():
        logger.debug("PDF ja em cache: %s", path.name)
        return path

    url = ELSEVIER_ARTICLE_URL.format(doi=paper.doi)
    headers = {
        "X-ELS-APIKey": api_key.strip(),
        "Accept": "application/pdf",
    }

    try:
        response = requests.get(url, headers=headers, stream=True, timeout=60)
    except requests.RequestException as e:
        logger.warning("Erro ao baixar PDF (DOI: %s): %s", paper.doi, e)
        return None

    if response.status_code != 200:
        logger.warning("PDF nao disponivel (DOI: %s, HTTP %d)", paper.doi, response.status_code)
        return None

    # Verificar se o conteudo e realmente PDF
    content_type = response.headers.get("Content-Type", "")
    if "pdf" not in content_type.lower() and "octet" not in content_type.lower():
        logger.warning("Resposta nao e PDF (DOI: %s, Content-Type: %s)", paper.doi, content_type)
        return None

    pdf_dir.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    logger.info("PDF baixado: %s (%.1f KB)", path.name, path.stat().st_size / 1024)
    return path


def download_and_store(
    papers: list,
    pdf_dir: Path,
    metadata_path: Path,
    api_key: str,
    max_workers: int | None = None,
) -> list[tuple[PaperMetadata, Optional[Path]]]:
    """
    Para cada PaperMetadata: baixa PDF (concorrente) e append metadados.

    V2: downloads concorrentes, deduplicacao de metadados.
    """
    ensure_dirs(pdf_dir, metadata_path.parent)
    workers = max_workers or app_config.PDF_DOWNLOAD_WORKERS

    # Filtrar papers validos e evitar duplicatas no JSONL
    existing_dois = _load_existing_dois(metadata_path)
    valid_papers = [p for p in papers if isinstance(p, PaperMetadata)]

    results: list[tuple[PaperMetadata, Optional[Path]]] = []

    def _download_one(paper: PaperMetadata) -> tuple[PaperMetadata, Optional[Path]]:
        path = download_pdf(paper, pdf_dir=pdf_dir, api_key=api_key)
        return (paper, path)

    logger.info("Baixando %d PDFs (workers=%d)...", len(valid_papers), workers)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_download_one, p): p for p in valid_papers}
        for future in as_completed(futures):
            try:
                paper, path = future.result()
                results.append((paper, path))
                # Append metadados apenas se DOI nao esta no JSONL
                if paper.doi.strip() not in existing_dois:
                    append_metadata_line(paper, metadata_path)
                    existing_dois.add(paper.doi.strip())
            except Exception as e:
                paper = futures[future]
                logger.error("Erro ao processar %s: %s", paper.doi, e)
                results.append((paper, None))

    downloaded = sum(1 for _, p in results if p is not None)
    logger.info("Download concluido: %d/%d PDFs obtidos.", downloaded, len(valid_papers))
    return results
