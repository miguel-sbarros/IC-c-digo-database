"""
Answer synthesis: LLM writer grounded nas evidências (spec §13).

Entrada: query original, lista de evidências, lista de conflitos.
Saída: CanonicalOutput com answer escrito pelo LLM (só números das evidências),
evidence e conflicts preservados.
Usa OPENAI_API_KEY do config se api_key não for passada.
"""
import json
import re
from typing import List, Optional

from app.models import CanonicalOutput, ConflictGroup, EvidenceItem


def _build_prompt(query: str, evidence: List[EvidenceItem], conflicts: List) -> str:
    """Monta o prompt para o LLM: query + evidências + conflitos."""
    parts = [
        "Você é um assistente que escreve respostas curtas e acadêmicas baseadas apenas nas evidências fornecidas.",
        "Regra: use APENAS números que apareçam nas evidências; não invente valores.",
        "",
        "Pergunta do usuário:",
        query,
        "",
        "Evidências (quote, valor extraído, DOI, autores, ano):",
    ]
    for i, e in enumerate(evidence, 1):
        parts.append(f"  {i}. valor={e.value!r} | DOI={e.doi} | {e.authors}, {e.year} | quote: {e.quote[:200]}...")
    if conflicts:
        parts.append("")
        parts.append("Conflitos (estudos reportam valores diferentes):")
        for c in conflicts:
            parts.append(f"  Resumo: {c.summary}")
            for it in c.items:
                parts.append(f"    DOI={it.doi} ano={it.year} valor={it.value}")
    parts.append("")
    parts.append("Responda APENAS com um JSON válido com uma chave 'answer', contendo uma string com a resposta (1-3 frases). Se houver conflito, explicite em 1-2 frases. Exemplo: {\"answer\": \"...\"}")
    return "\n".join(parts)


def _parse_llm_answer(raw: str) -> Optional[str]:
    """Extrai o campo 'answer' do JSON retornado pelo LLM."""
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    # Tentar extrair JSON de um bloco markdown ```json ... ```
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if m:
        raw = m.group(1)
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and "answer" in obj:
            return str(obj["answer"]).strip()
        return None
    except (json.JSONDecodeError, TypeError):
        return None


def synthesize_answer(
    query: str,
    evidence: List[EvidenceItem],
    conflicts: List,
    api_key: Optional[str] = None,
) -> Optional[CanonicalOutput]:
    """
    Gera a resposta final via LLM (OpenAI), grounded nas evidências.

    Só escreve o campo 'answer'; evidence e conflicts são preservados.
    Retorna None se api_key estiver vazia ou a chamada à API falhar (use template como fallback).
    """
    try:
        from openai import OpenAI
    except ImportError:
        return None

    # Se o chamador passou explicitamente api_key="", não usar config (teste / desabilitar LLM)
    if api_key is not None and not (api_key or "").strip():
        return None
    key = (api_key or "").strip()
    if not key:
        try:
            from app import config as app_config
            key = (getattr(app_config, "OPENAI_API_KEY", "") or "").strip()
        except Exception:
            pass
    if not key:
        return None

    prompt = _build_prompt(query, evidence, conflicts)
    try:
        client = OpenAI(api_key=key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You output only valid JSON with an 'answer' key. No other text."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=500,
        )
    except Exception:
        return None

    if not response or not response.choices:
        return None
    content = (response.choices[0].message.content or "").strip()
    answer = _parse_llm_answer(content)
    if answer is None:
        answer = content if content else "Resposta não disponível."
    return CanonicalOutput(answer=answer, evidence=evidence, conflicts=conflicts)
