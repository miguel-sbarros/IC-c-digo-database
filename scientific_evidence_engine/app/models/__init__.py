"""Modelos de dados do Scientific Evidence Engine."""
from .schemas import (
    QuerySpec,
    PaperMetadata,
    Chunk,
    EvidenceItem,
    ConflictItem,
    ConflictGroup,
    CanonicalOutput,
)

__all__ = [
    "QuerySpec",
    "PaperMetadata",
    "Chunk",
    "EvidenceItem",
    "ConflictItem",
    "ConflictGroup",
    "CanonicalOutput",
]
