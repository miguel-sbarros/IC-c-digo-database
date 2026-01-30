"""
Extração de texto a partir de PDF (spec §9.1).

V1: PyMuPDF (fitz) — melhor esforço. Saída: texto bruto.
"""
from pathlib import Path
from typing import Union


def extract_text(pdf_path: Union[Path, str]) -> str:
    """
    Extrai texto bruto de um arquivo PDF.

    Retorna string com o texto de todas as páginas concatenado.
    Retorna "" se o arquivo não existir ou ocorrer erro na extração.
    """
    path = Path(pdf_path) if isinstance(pdf_path, str) else pdf_path
    if not path.exists() or not path.is_file():
        return ""

    try:
        import fitz  # PyMuPDF
    except ImportError:
        return ""

    try:
        doc = fitz.open(path)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        doc.close()
        return "\n".join(parts) if parts else ""
    except Exception:
        return ""
