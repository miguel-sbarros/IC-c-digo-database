"""Pytest config: adiciona scientific_evidence_engine ao path."""
import sys
from pathlib import Path

# Raiz do repositório (IC-c-digo-database)
ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "scientific_evidence_engine"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
