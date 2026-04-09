"""Modelos de dados do Scientific Evidence Engine."""
from .schemas import (
    CanonicalOutput,
    Chunk,
    ConflictGroup,
    ConflictItem,
    EvidenceItem,
    PaperMetadata,
    QuerySpec,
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
