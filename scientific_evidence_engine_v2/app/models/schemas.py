"""Modelos de dados (Pydantic v2) — V2 com suporte multi-unidade e mais evidencias."""
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class QuerySpec(BaseModel):
    """Entendimento da pergunta do usuario."""

    parameter: str = Field(..., description="Ex: efficiency, temperature, pressure")
    entity: str = Field(..., description="Ex: Haber-Bosch process")
    unit_hint: Optional[str] = Field(None, description="Ex: %, K, bar, mol/L")
    keywords: list[str] = Field(default_factory=list, description="Termos adicionais para busca")
    language: str = Field(default="en", description="Idioma detectado: en, pt")


class PaperMetadata(BaseModel):
    """Metadados de um artigo."""

    title: str
    authors: str = Field(..., description='Ex: "Sobrenome et al."')
    year: int
    doi: str
    abstract: Optional[str] = None
    source: str = Field(default="scopus", description='Ex: "scopus"')
    pdf_url: Optional[str] = None


class Chunk(BaseModel):
    """Trecho de documento com metadados."""

    chunk_id: str
    doi: str
    authors: str
    year: int
    section: Optional[str] = None
    page: Optional[int] = None
    text: str


class EvidenceItem(BaseModel):
    """Uma evidencia auditavel (quote + metadados)."""

    quote: str = Field(..., description="1-3 frases com numero explicito")
    doi: str
    authors: str
    year: int
    value: str = Field(..., description="Valor extraido do quote, ex: 97-98%, 350 K, 200 bar")


class ConflictItem(BaseModel):
    """Um valor em conflito (DOI, ano, valor)."""

    doi: str
    year: int
    value: str


class ConflictGroup(BaseModel):
    """Um grupo de conflito (resumo + itens)."""

    summary: str
    items: list[ConflictItem]


class CanonicalOutput(BaseModel):
    """Saida JSON canonica do pipeline."""

    answer: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    conflicts: list[ConflictGroup] = Field(default_factory=list)

    @field_validator("evidence")
    @classmethod
    def evidence_max(cls, v: list) -> list:
        if len(v) > 10:
            raise ValueError("evidence deve ter no maximo 10 itens")
        return v
