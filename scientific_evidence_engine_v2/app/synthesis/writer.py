"""
Answer synthesis: LLM writer grounded nas evidencias.

V2: prompt melhorado com instrucoes mais claras, modelo configuravel,
suporte a mais evidencias, e resposta bilíngue (pt/en).
"""
import json
import logging
import re
from typing import List, Optional

from app.models import CanonicalOutput, ConflictGroup, EvidenceItem

logger = logging.getLogger(__name__)


def _build_prompt(
    query: str,
    evidence: List[EvidenceItem],
    conflicts: List[ConflictGroup],
    language: str = "pt",
) -> str:
    """Monta o prompt para o LLM."""
    if language == "pt":
        system_intro = (
            "Voce e um assistente academico que escreve respostas curtas e precisas "
            "baseadas APENAS nas evidencias fornecidas. "
            "Regras:\n"
            "1. Use APENAS numeros que aparecem nas evidencias — nao invente valores.\n"
            "2. Cite a fonte (autores, ano) ao mencionar cada valor.\n"
            "3. Se houver conflito entre valores, explique a discrepancia de forma neutra.\n"
            "4. Responda em portugues.\n"
            "5. Limite: 3-5 frases."
        )
    else:
        system_intro = (
            "You are an academic assistant that writes short, precise answers "
            "based ONLY on the provided evidence. "
            "Rules:\n"
            "1. Use ONLY numbers from the evidence — do not invent values.\n"
            "2. Cite the source (authors, year) when mentioning each value.\n"
            "3. If there is a conflict between values, explain the discrepancy neutrally.\n"
            "4. Answer in English.\n"
            "5. Limit: 3-5 sentences."
        )

    parts = [
        system_intro,
        "",
        "Pergunta / Question:",
        query,
        "",
        "Evidencias / Evidence:",
    ]
    for i, e in enumerate(evidence, 1):
        quote_display = e.quote[:300] + "..." if len(e.quote) > 300 else e.quote
        parts.append(
            f"  {i}. valor={e.value!r} | DOI={e.doi} | {e.authors}, {e.year}\n"
            f"     quote: \"{quote_display}\""
        )

    if conflicts:
        parts.append("")
        parts.append("Conflitos / Conflicts:")
        for c in conflicts:
            parts.append(f"  {c.summary}")
            for it in c.items:
                parts.append(f"    DOI={it.doi} ({it.year}): {it.value}")

    parts.append("")
    parts.append(
        "Responda APENAS com JSON valido: {\"answer\": \"sua resposta aqui\"}. "
        "Nao inclua nenhum outro texto fora do JSON."
    )
    return "\n".join(parts)


def _parse_llm_answer(raw: str) -> Optional[str]:
    """Extrai o campo 'answer' do JSON retornado pelo LLM."""
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    # Extrair JSON de bloco markdown
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if m:
        raw = m.group(1)
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and "answer" in obj:
            return str(obj["answer"]).strip()
        return None
    except (json.JSONDecodeError, TypeError):
        # Tentar extrair qualquer JSON do texto
        m = re.search(r"\{[^{}]*\"answer\"\s*:\s*\"([^\"]+)\"[^{}]*\}", raw)
        if m:
            return m.group(1).strip()
        return None


def synthesize_answer(
    query: str,
    evidence: List[EvidenceItem],
    conflicts: List[ConflictGroup],
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    language: str = "pt",
) -> Optional[CanonicalOutput]:
    """
    Gera a resposta final via LLM (OpenAI), grounded nas evidencias.

    V2: modelo configuravel, prompt bilíngue, melhor error handling.
    """
    try:
        from openai import OpenAI
    except ImportError:
        logger.warning("openai nao instalado — usando template como fallback.")
        return None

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

    if not model:
        try:
            from app import config as app_config
            model = app_config.OPENAI_MODEL
        except Exception:
            model = "gpt-4o-mini"

    prompt = _build_prompt(query, evidence, conflicts, language)
    logger.info("Gerando resposta via LLM (model=%s, %d evidencias)...", model, len(evidence))

    try:
        client = OpenAI(api_key=key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You output only valid JSON with an 'answer' key. No other text.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=800,
        )
    except Exception as e:
        logger.error("Erro na chamada OpenAI: %s", e)
        return None

    if not response or not response.choices:
        logger.warning("OpenAI retornou resposta vazia.")
        return None

    content = (response.choices[0].message.content or "").strip()
    answer = _parse_llm_answer(content)
    if answer is None:
        answer = content if content else "Resposta nao disponivel."
        logger.warning("Nao foi possivel parsear JSON do LLM. Usando texto bruto.")

    logger.info("Resposta LLM gerada com sucesso.")
    return CanonicalOutput(answer=answer, evidence=evidence, conflicts=conflicts)
