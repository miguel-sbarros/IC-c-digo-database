# Scientific Evidence Engine — V1

Motor de evidência científica que responde perguntas sobre parâmetros de processos (ex.: eficiência do processo Haber-Bosch) a partir de artigos científicos. O pipeline busca literatura via Scopus/Elsevier, processa PDFs, recupera trechos relevantes, extrai valores numéricos e produz uma resposta estruturada com evidências auditáveis e detecção de conflitos.

## Visão geral do fluxo

1. **Query understanding** — A pergunta do usuário é parseada em `QuerySpec` (parâmetro, entidade, unidade, keywords).
2. **Literature retrieval** — Busca no Scopus (Elsevier API) por artigos relacionados.
3. **Storage** — Download e armazenamento de PDFs e metadados em `data/pdfs` e `data/metadata/papers.jsonl`.
4. **Document processing** — Extração de texto dos PDFs (PyMuPDF) e chunking (LangChain).
5. **Evidence retrieval** — Recuperação de chunks relevantes (filtro por entidade/parâmetro, ranking por seção e keywords).
6. **Evidence extraction** — Seleção de citações, extração de candidatos numéricos, limpeza e seleção final (até 2 itens).
7. **Conflict detection** — Detecção de conflitos entre valores das evidências.
8. **Synthesis** — Resposta final: template ou síntese via OpenAI (se API key configurada); saída em formato canônico (`CanonicalOutput`).

## Estrutura do projeto

```
scientific_evidence_engine/
├── app/
│   ├── main.py              # CLI: --query, --top_papers, --top_chunks, --skip_download
│   ├── config.py             # Paths, ELSEVIER_API_KEY, OPENAI_API_KEY, limites
│   ├── pipeline.py           # Orquestração do pipeline → CanonicalOutput
│   ├── evidence/             # Seleção, limpeza, numérico, conflitos
│   ├── models/               # Schemas Pydantic (QuerySpec, PaperMetadata, Chunk, EvidenceItem, CanonicalOutput)
│   ├── processing/           # pdf_extract, chunker
│   ├── query/                # Parser da pergunta → QuerySpec
│   ├── rag/                  # retrieve (ranking de chunks)
│   ├── retrieval/            # elsevier (Scopus)
│   ├── storage/              # pdf_store (download e metadados)
│   └── synthesis/            # writer (template + OpenAI)
├── data/
│   ├── metadata/             # papers.jsonl
│   ├── pdfs/                 # PDFs baixados
│   └── outputs/              # Resultados por query (hash.json) e history.jsonl
├── requirements.txt
└── run_ui.py                 # Interface gráfica Tkinter
```

## Requisitos

- Python 3.x
- Dependências em `scientific_evidence_engine/requirements.txt`: `pydantic`, `requests`, `pymupdf`, `langchain-text-splitters`, `python-dotenv`, `pytest`, `openai`

## Configuração

Na raiz do repositório ou em `scientific_evidence_engine/` crie um arquivo `.env` (ou defina variáveis de ambiente):

- **`ELSEVIER_API_KEY`** — Para buscar no Scopus e baixar PDFs via Elsevier.
- **`OPENAI_API_KEY`** — (opcional) Para síntese da resposta com LLM; sem ela, a resposta é gerada por template.

## Uso

### CLI

A partir do diretório `scientific_evidence_engine`:

```bash
cd scientific_evidence_engine
python -m app.main --query "Me dê o parâmetro Efficiency of the Haber-Bosch process de acordo com referências"
```

Opções úteis:

- `--top_papers N` — Máximo de artigos a considerar (default: 8).
- `--top_chunks N` — Máximo de chunks na recuperação (default: 40).
- `--skip_download` — Não chama Scopus nem baixa PDFs; usa apenas cache local (PDFs em `data/pdfs` e `data/metadata/papers.jsonl`).

A saída é impressa no terminal e o resultado JSON é salvo em `data/outputs/<hash_da_query>.json`.

### Interface gráfica

```bash
cd scientific_evidence_engine
python run_ui.py
```

Permite digitar a pergunta, ver a resposta estruturada (evidências e conflitos) e salvar no histórico (`data/outputs/history.jsonl`).

### Uso programático

```python
from app.pipeline import run_pipeline

result = run_pipeline(
    "parâmetro Efficiency of the Haber-Bosch process de acordo com referências",
    top_papers=8,
    top_chunks=40,
    skip_download=False,
)
# result: CanonicalOutput (answer, evidence, conflicts)
print(result.answer)
print(result.evidence)
print(result.conflicts)
```

## Saída canônica

- **`answer`** — Texto da resposta.
- **`evidence`** — Lista de até 2 `EvidenceItem` (quote, doi, authors, year, value).
- **`conflicts`** — Lista de `ConflictGroup` (summary + itens com doi, year, value) quando há divergência entre valores.

## Testes

Na raiz do repositório:

```bash
pytest tests/ -v
```

Há testes por etapa (modelos, query parser, Elsevier, pdf_store, pdf_extract, chunker, numeric, retrieve, selector/cleaning, evidence selection, pipeline, conflict, writer, CLI) em `tests/test_etapa*.py`.
