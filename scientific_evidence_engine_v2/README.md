# Scientific Evidence Engine — V2

Motor de busca de evidencias cientificas que responde perguntas sobre parametros de processos industriais/quimicos, buscando na literatura cientifica (Scopus), extraindo valores numericos de PDFs e detectando conflitos entre estudos.

## Mudancas V1 → V2

### 1. Funcionalidade do Algoritmo

| Aspecto | V1 | V2 |
|---------|----|----|
| **Unidades suportadas** | Apenas `%` (percentuais) | `%`, `°C`, `K`, `bar`, `atm`, `MPa`, `kPa`, `mol/L`, `g/L`, `ppm`, `ppb`, `kJ/mol`, `kW`, `kg/h`, notacao cientifica, `±` |
| **Deteccao de secoes** | Nao detectava secoes dos PDFs | Detecta automaticamente: Abstract, Introduction, Methods, Results, Discussion, Conclusions, References |
| **Extracao por pagina** | Texto concatenado (sem paginas) | Extrai por pagina, preservando numero da pagina e secao detectada |
| **Deteccao de conflitos** | Comparava apenas 2 evidencias | Comparacao pairwise de N evidencias, agrupada por unidade |
| **Max evidencias** | Fixo em 2 | Configuravel (default 5, max 10) |
| **Tolerancia de conflito** | Exata (sem margem) | Tolerancia relativa de 5% para valores proximos |
| **Quote extraction** | Janela de 1-3 frases, estrito | Janela de 1-5 frases com fallback (parametro+numero sem exigir entidade) |
| **Deteccao de idioma** | Nao tinha | Detecta pt/en e adapta respostas |
| **Vocabulario de dominio** | Limitado | ~30 parametros conhecidos (efficiency, conversion, selectivity, temperature, pressure, etc.) com sinonimos pt/en |

### 2. Otimizacao de Performance

| Aspecto | V1 | V2 |
|---------|----|----|
| **Download de PDFs** | Sequencial (1 por vez) | Concorrente com `ThreadPoolExecutor` (default 4 workers) |
| **Deteccao numerica no filtro** | Chamava `extract_candidates()` completo (regex pesado) | Pattern rapido `_HAS_NUMBER` para pre-filtro |
| **Scoring no ranking** | Recalculava em cada comparacao do sort | Pre-computa scores antes do sort |
| **Filtragem de chunks** | Filtro estrito (entidade+parametro+numero) - falhava silenciosamente | Fallback progressivo em 3 niveis: (1) entity+param+num, (2) entity+param, (3) param+num |
| **Deduplicacao de metadados** | Appends duplicados no JSONL a cada execucao | Verifica DOIs existentes antes de appendar |
| **Chunks** | 800 chars, 200 overlap | 1000 chars, 250 overlap (melhor contexto, configuravel via env) |
| **Retry HTTP** | Sem retry | Retry com backoff exponencial (3 tentativas) para Scopus API |
| **Scoring** | Linear (1 ponto por keyword) | Logaritmico (evita dominio por repeticao) + bonus recencia |

### 3. Facilidade de Pesquisa pelo Usuario

| Aspecto | V1 | V2 |
|---------|----|----|
| **CLI interativo** | Apenas via `--query` | Modo interativo (`--interactive`) com loop de perguntas e exemplos numerados |
| **Exemplos de query** | Nenhum | 4 exemplos prontos no modo interativo e 3 botoes na UI |
| **Output formatado** | Texto simples | Output estruturado com separadores, numeracao, e cores (terminal) |
| **Progresso** | Nenhum feedback | Callback de progresso em 8 etapas (visivel no CLI e na UI) |
| **Exportacao** | Apenas JSON automatico | Exportar JSON ou TXT via menu (UI) ou `--export` (CLI) |
| **UI configuravel** | Campos fixos | Painel de configuracoes inline (max artigos, max chunks, cache local) |
| **Barra de progresso** | Nenhuma | Barra indeterminada na UI durante processamento |
| **Menu** | Nenhum | Menu com Arquivo (exportar, abrir pasta) e Ajuda (sobre) |
| **Verbose mode** | Nao tinha | `--verbose` mostra quotes completos no CLI |
| **Formatos de query** | Apenas "parametro X of the Y process" | Aceita multiplos formatos: portugues, ingles, com/sem "parametro", por nome de processo |

### 4. Outras Melhorias

| Aspecto | V1 | V2 |
|---------|----|----|
| **Pydantic** | v1 API (`@validator`, `.dict()`, `.json()`) | v2 API (`@field_validator`, `.model_dump()`, `.model_dump_json()`) |
| **Logging** | Nenhum | Logging estruturado em todos os modulos (`logging` stdlib) |
| **Testes** | Scripts manuais (`if __name__`) | Pytest com 7 modulos de teste, ~50 test cases |
| **Error handling** | Erros silenciosos (return vazio) | Erros logados com contexto (DOI, HTTP status, etc.) |
| **Validacao de PDF** | Sem validacao | Verifica `Content-Type` antes de salvar |
| **Limpeza de texto** | Apenas espacos | Corrige hifenizacao de fim de linha, normaliza Unicode (en-dash, aspas curvas, caracteres de controle) |
| **Prompt LLM** | Basico | Bilingue (pt/en), com instrucoes claras de citacao e formatacao |
| **Modelo LLM** | Hardcoded `gpt-4o-mini` | Configuravel via env `OPENAI_MODEL` |
| **Chunk size/overlap** | Hardcoded | Configuravel via env `CHUNK_SIZE` e `CHUNK_OVERLAP` |
| **Rate limiting** | Sem tratamento | Detecta HTTP 429 e aguarda com backoff |
| **Separadores de chunk** | 4 (`\n\n`, `\n`, `. `, ` `) | 6 (`\n\n`, `\n`, `. `, `; `, `, `, ` `) — melhor integridade de frases |

## Estrutura do Projeto

```
scientific_evidence_engine_v2/
├── app/
│   ├── __init__.py
│   ├── config.py              # Configuracao, logging, env vars
│   ├── main.py                # CLI (modo direto + interativo)
│   ├── pipeline.py            # Orquestracao do pipeline
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py         # Modelos Pydantic v2
│   ├── query/
│   │   ├── __init__.py
│   │   └── parser.py          # Parser com vocabulario de dominio
│   ├── retrieval/
│   │   ├── __init__.py
│   │   └── elsevier.py        # Scopus API com retry
│   ├── storage/
│   │   ├── __init__.py
│   │   └── pdf_store.py       # Downloads concorrentes + dedup
│   ├── processing/
│   │   ├── __init__.py
│   │   ├── pdf_extract.py     # Extracao por pagina + secoes
│   │   └── chunker.py         # Chunking por pagina
│   ├── rag/
│   │   ├── __init__.py
│   │   └── retrieve.py        # Retrieval com fallback progressivo
│   ├── evidence/
│   │   ├── __init__.py
│   │   ├── numeric.py         # Detector multi-unidade
│   │   ├── selector.py        # Quote com janela expandida
│   │   ├── cleaning.py        # Limpeza Unicode + hifenizacao
│   │   ├── selection.py       # Selecao priorizada por valor
│   │   └── conflict.py        # Conflito pairwise N-way
│   └── synthesis/
│       ├── __init__.py
│       └── writer.py          # LLM bilingue, modelo configuravel
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_parser.py         # 11 testes
│   ├── test_numeric.py        # 16 testes
│   ├── test_conflict.py       # 10 testes
│   ├── test_retrieve.py       # 9 testes
│   ├── test_selector.py       # 8 testes
│   ├── test_cleaning.py       # 7 testes
│   └── test_selection.py      # 4 testes
├── run_ui.py                  # GUI Tkinter V2
├── requirements.txt           # Dependencias (Pydantic v2)
├── .gitignore
└── README.md
```

## Instalacao

```bash
cd scientific_evidence_engine_v2
pip install -r requirements.txt
```

## Configuracao

Crie um arquivo `.env` na raiz do projeto:

```env
ELSEVIER_API_KEY=sua_chave_scopus
OPENAI_API_KEY=sua_chave_openai        # opcional (para sintese LLM)

# Opcionais:
TOP_PAPERS=10
TOP_CHUNKS=60
MAX_EVIDENCE=5
OPENAI_MODEL=gpt-4o-mini
CHUNK_SIZE=1000
CHUNK_OVERLAP=250
PDF_DOWNLOAD_WORKERS=4
LOG_LEVEL=INFO
```

## Uso

### CLI — modo direto
```bash
cd scientific_evidence_engine_v2
python -m app.main --query "Efficiency of the Haber-Bosch process"
python -m app.main --query "..." --top_papers 15 --verbose
python -m app.main --query "..." --export resultado.json --skip_download
```

### CLI — modo interativo
```bash
python -m app.main --interactive
```

### GUI
```bash
python run_ui.py
```

### Programatico
```python
from app.pipeline import run_pipeline

result = run_pipeline("Efficiency of the Haber-Bosch process")
print(result.answer)
for e in result.evidence:
    print(f"  {e.value} — {e.authors}, {e.year} (DOI: {e.doi})")
```

## Testes

```bash
cd scientific_evidence_engine_v2
python -m pytest tests/ -v
```

## Fluxo do Pipeline

```
Query do usuario
       |
  [1] Query Understanding (parser.py)
       | → QuerySpec (parametro, entidade, unidade, idioma, keywords)
       |
  [2] Literature Retrieval (elsevier.py)
       | → Scopus API com retry (max N artigos)
       |
  [3] PDF Download (pdf_store.py)
       | → Downloads concorrentes, dedup de metadados
       |
  [4] Document Processing (pdf_extract.py + chunker.py)
       | → Extracao por pagina com deteccao de secao
       | → Chunking preservando pagina e secao
       |
  [5] Evidence Retrieval (retrieve.py)
       | → Filtro com fallback progressivo (3 niveis)
       | → Scoring logaritmico + bonus secao/recencia
       |
  [6] Evidence Extraction (selector.py + numeric.py + cleaning.py)
       | → Quote minima com janela expandida (1-5 frases)
       | → Deteccao multi-unidade (%, °C, K, bar, etc.)
       |
  [7] Final Selection (selection.py)
       | → Max N evidencias com DOIs distintos, prioridade por valor
       |
  [8] Conflict Detection (conflict.py)
       | → Pairwise N-way, agrupado por unidade, com tolerancia
       |
  [9] Answer Synthesis (writer.py)
       | → LLM bilingue ou template com citacoes
       |
  CanonicalOutput (answer + evidence + conflicts)
```
