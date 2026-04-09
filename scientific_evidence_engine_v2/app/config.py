"""Configuracao, constantes e logging (env + defaults)."""
import logging
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths relativos ao diretorio do projeto (scientific_evidence_engine_v2)
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PDF_DIR = DATA_DIR / "pdfs"
METADATA_DIR = DATA_DIR / "metadata"
OUTPUTS_DIR = DATA_DIR / "outputs"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def setup_logging(level: str | None = None) -> None:
    """Configura logging global. Pode ser chamada varias vezes."""
    lvl = getattr(logging, (level or LOG_LEVEL), logging.INFO)
    logging.basicConfig(format=LOG_FORMAT, level=lvl, stream=sys.stderr, force=True)


setup_logging()
logger = logging.getLogger("evidence_engine")


# ---------------------------------------------------------------------------
# .env
# ---------------------------------------------------------------------------
def _load_env() -> None:
    """Carrega variaveis do .env (cwd, project/.env, repo/.env)."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
        load_dotenv(PROJECT_ROOT / ".env")
        load_dotenv(PROJECT_ROOT.parent / ".env")
    except ImportError:
        pass


_load_env()

# ---------------------------------------------------------------------------
# API keys
# ---------------------------------------------------------------------------
ELSEVIER_API_KEY: str = os.getenv("ELSEVIER_API_KEY", "")
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

# ---------------------------------------------------------------------------
# Limites configuráveis (podem ser overridden via env)
# ---------------------------------------------------------------------------
TOP_PAPERS_DEFAULT: int = int(os.getenv("TOP_PAPERS", "10"))
TOP_CHUNKS_DEFAULT: int = int(os.getenv("TOP_CHUNKS", "60"))
MAX_EVIDENCE_ITEMS: int = int(os.getenv("MAX_EVIDENCE", "5"))

# Modelo OpenAI (configurável)
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Concorrência de download de PDFs
PDF_DOWNLOAD_WORKERS: int = int(os.getenv("PDF_DOWNLOAD_WORKERS", "4"))

# Chunk config
CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "250"))
