"""Configuração e constantes (env + defaults)."""
import os
from pathlib import Path

# Paths relativos ao diretório do projeto (scientific_evidence_engine)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PDF_DIR = DATA_DIR / "pdfs"
METADATA_DIR = DATA_DIR / "metadata"
OUTPUTS_DIR = DATA_DIR / "outputs"


def _load_env():
    """Carrega variáveis do .env (cwd, scientific_evidence_engine/.env, repositório/.env)."""
    try:
        from dotenv import load_dotenv
        load_dotenv()  # diretório de trabalho atual (ex: raiz do repo)
        load_dotenv(PROJECT_ROOT / ".env")
        load_dotenv(PROJECT_ROOT.parent / ".env")
    except ImportError:
        pass


_load_env()

# API (lida por dotenv a partir de .env)
ELSEVIER_API_KEY = os.getenv("ELSEVIER_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Limites V1
TOP_PAPERS_DEFAULT = 8
TOP_CHUNKS_DEFAULT = 40
MAX_EVIDENCE_ITEMS = 2
