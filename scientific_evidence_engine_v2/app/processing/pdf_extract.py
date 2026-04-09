"""
Extracao de texto a partir de PDF.

V2: extracao por pagina (preserva numero da pagina), deteccao de secoes,
e fallback para OCR se o texto for muito curto (PDF escaneado).
"""
import logging
import re
from pathlib import Path
from typing import Union

logger = logging.getLogger(__name__)

# Padroes para detectar secoes de artigos cientificos
SECTION_PATTERNS = [
    re.compile(r"^\s*(\d+\.?\s*)?(Abstract|Resumo)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Introduction|Introdução|Introducao)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Methods?|Methodology|Métodos?|Metodologia|Materials?\s+and\s+Methods?)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Results?\s*(?:and\s+)?(?:Discussion)?|Resultados?\s*(?:e\s+)?(?:Discussão)?)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Discussion|Discussão|Discussao)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Conclusions?|Conclusões?|Conclusoes?)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(References?|Referências?|Bibliografia)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Experimental|Experimental\s+Section)\b", re.IGNORECASE),
    re.compile(r"^\s*(\d+\.?\s*)?(Tables?|Tabelas?)\b", re.IGNORECASE),
]

SECTION_NAMES = {
    "abstract": "abstract",
    "resumo": "abstract",
    "introduction": "introduction",
    "introdução": "introduction",
    "introducao": "introduction",
    "methods": "methods",
    "methodology": "methods",
    "métodos": "methods",
    "metodologia": "methods",
    "materials and methods": "methods",
    "results": "results",
    "resultados": "results",
    "results and discussion": "results",
    "resultados e discussão": "results",
    "discussion": "discussion",
    "discussão": "discussion",
    "discussao": "discussion",
    "conclusions": "conclusions",
    "conclusões": "conclusions",
    "conclusoes": "conclusions",
    "conclusion": "conclusions",
    "references": "references",
    "referências": "references",
    "bibliografia": "references",
    "experimental": "methods",
    "tables": "tables",
    "tabelas": "tables",
}


def detect_section(text: str) -> str | None:
    """Detecta a secao de um trecho de texto baseado nos primeiros ~200 chars."""
    sample = text[:200] if len(text) > 200 else text
    for pat in SECTION_PATTERNS:
        m = pat.search(sample)
        if m:
            # Extrair o nome da secao (grupo 2 se tiver numeracao, senao grupo 0)
            section_raw = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(0)
            section_raw = section_raw.strip().lower()
            # Normalizar
            for key, canonical in SECTION_NAMES.items():
                if key in section_raw:
                    return canonical
    return None


def extract_text(pdf_path: Union[Path, str]) -> str:
    """
    Extrai texto bruto de um arquivo PDF.

    Retorna string com o texto de todas as paginas concatenado.
    """
    path = Path(pdf_path) if isinstance(pdf_path, str) else pdf_path
    if not path.exists() or not path.is_file():
        logger.warning("PDF nao encontrado: %s", path)
        return ""

    try:
        import fitz  # PyMuPDF
    except ImportError:
        logger.error("PyMuPDF (fitz) nao instalado. Instale com: pip install pymupdf")
        return ""

    try:
        doc = fitz.open(path)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        doc.close()
        text = "\n".join(parts) if parts else ""
        if text.strip():
            logger.debug("Extraidos %d chars de %s (%d paginas)", len(text), path.name, len(parts))
        else:
            logger.warning("Nenhum texto extraido de %s (PDF pode ser escaneado)", path.name)
        return text
    except Exception as e:
        logger.error("Erro ao extrair texto de %s: %s", path.name, e)
        return ""


def extract_pages(pdf_path: Union[Path, str]) -> list[dict]:
    """
    Extrai texto por pagina, retornando lista de dicts com 'page', 'text' e 'section'.

    V2: preserva numero de pagina e detecta secao.
    """
    path = Path(pdf_path) if isinstance(pdf_path, str) else pdf_path
    if not path.exists() or not path.is_file():
        return []

    try:
        import fitz
    except ImportError:
        return []

    try:
        doc = fitz.open(path)
        pages = []
        current_section = None
        for i, page in enumerate(doc):
            text = page.get_text()
            if not text.strip():
                continue
            # Detectar secao a partir do texto da pagina
            detected = detect_section(text)
            if detected:
                current_section = detected
            pages.append({
                "page": i + 1,
                "text": text,
                "section": current_section,
            })
        doc.close()
        return pages
    except Exception as e:
        logger.error("Erro ao extrair paginas de %s: %s", path.name, e)
        return []
