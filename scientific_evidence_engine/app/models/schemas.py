"""Modelos de dados (Pydantic) conforme especificação V1."""
from typing import Optional

from pydantic import BaseModel, Field, validator


# --- 5.1 QuerySpec ---
class QuerySpec(BaseModel):
    """Entendimento da pergunta do usuário."""

    parameter: str = Field(..., description="Ex: efficiency")
    entity: str = Field(..., description="Ex: Haber-Bosch process")
    unit_hint: Optional[str] = Field(None, description="Ex: %, percent")
    keywords: list[str] = Field(default_factory=list, description="Termos adicionais para busca")


# --- 5.2 PaperMetadata ---
class PaperMetadata(BaseModel):
    """Metadados de um artigo."""

    title: str
    authors: str = Field(..., description='Ex: "Sobrenome et al."')
    year: int
    doi: str
    abstract: Optional[str] = None
    source: str = Field(..., description='Ex: "scopus"')
    pdf_url: Optional[str] = None


# --- 5.3 Chunk ---
class Chunk(BaseModel):
    """Trecho de documento com metadados."""

    chunk_id: str
    doi: str
    authors: str
    year: int
    section: Optional[str] = None
    page: Optional[int] = None
    text: str


# --- 5.4 EvidenceItem ---
class EvidenceItem(BaseModel):
    """Uma evidência auditável (quote + metadados)."""

    quote: str = Field(..., description="1–3 frases com número explícito")
    doi: str
    authors: str
    year: int
    value: str = Field(..., description="Valor extraído do quote, ex: 97–98%")


# --- Conflito (spec §2.2) ---
class ConflictItem(BaseModel):
    """Um valor em conflito (DOI, ano, valor)."""

    doi: str
    year: int
    value: str


class ConflictGroup(BaseModel):
    """Um grupo de conflito (resumo + itens)."""

    summary: str
    items: list[ConflictItem]


# --- Saída canônica (spec §2.2) ---
class CanonicalOutput(BaseModel):
    """Saída JSON canônica do pipeline (evidence com no máximo 2 itens)."""

    answer: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    conflicts: list[ConflictGroup] = Field(default_factory=list)

    @validator("evidence")
    def evidence_max_two(cls, v):
        if len(v) > 2:
            raise ValueError("evidence deve ter no máximo 2 itens")
        return v
