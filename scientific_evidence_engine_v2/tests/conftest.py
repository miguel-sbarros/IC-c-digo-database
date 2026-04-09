"""Pytest configuration and shared fixtures."""
import sys
from pathlib import Path

# Adiciona o diretorio do projeto ao path
_project = Path(__file__).resolve().parent.parent
if str(_project) not in sys.path:
    sys.path.insert(0, str(_project))
