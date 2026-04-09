"""
CLI entrypoint — V2: modo interativo, output formatado, e exportacao JSON.

Uso:
  python -m app.main --query "sua pergunta"
  python -m app.main --interactive
  python -m app.main --query "..." --top_papers 10 --export resultado.json
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from app import config as app_config
from app.pipeline import run_pipeline


def _format_output(result, verbose: bool = False) -> str:
    """Formata CanonicalOutput para texto legivel no terminal."""
    lines: list[str] = []
    lines.append("")
    lines.append("=" * 70)
    lines.append("  RESPOSTA")
    lines.append("=" * 70)
    lines.append(result.answer)
    lines.append("")

    if result.evidence:
        lines.append("-" * 70)
        lines.append(f"  EVIDENCIAS ({len(result.evidence)} encontradas)")
        lines.append("-" * 70)
        for i, e in enumerate(result.evidence, 1):
            lines.append(f"\n  [{i}] {e.authors}, {e.year}")
            lines.append(f"      DOI: {e.doi}")
            lines.append(f"      Valor: {e.value}")
            if verbose:
                lines.append(f"      Quote: \"{e.quote}\"")
            else:
                quote_short = (e.quote[:120] + "...") if len(e.quote) > 120 else e.quote
                lines.append(f"      Quote: \"{quote_short}\"")

    if result.conflicts:
        lines.append("")
        lines.append("-" * 70)
        lines.append("  CONFLITOS DETECTADOS")
        lines.append("-" * 70)
        for c in result.conflicts:
            lines.append(f"\n  {c.summary}")
            for it in c.items:
                lines.append(f"    - DOI: {it.doi} ({it.year}): {it.value}")

    lines.append("")
    lines.append("=" * 70)
    return "\n".join(lines)


def _progress_callback(stage: str, message: str) -> None:
    """Callback de progresso para o CLI."""
    icons = {
        "parsing": "[1/8]",
        "searching": "[2/8]",
        "downloading": "[3/8]",
        "loading": "[3/8]",
        "processing": "[4/8]",
        "retrieving": "[5/8]",
        "extracting": "[6/8]",
        "synthesizing": "[7/8]",
        "done": "[8/8]",
    }
    icon = icons.get(stage, "[...]")
    print(f"  {icon} {message}", flush=True)


def _run_interactive() -> None:
    """Modo interativo: loop de perguntas no terminal."""
    print("\n  Scientific Evidence Engine V2 - Modo Interativo")
    print("  Digite 'sair' ou 'quit' para encerrar.\n")

    examples = [
        "Me de o parametro Efficiency of the Haber-Bosch process de acordo com referencias",
        "What is the conversion rate of the Fischer-Tropsch process?",
        "Qual a temperatura ideal do processo Claus?",
        "Pressure conditions for ammonia synthesis",
    ]
    print("  Exemplos de perguntas:")
    for i, ex in enumerate(examples, 1):
        print(f"    {i}. {ex}")
    print()

    while True:
        try:
            query = input("  Pergunta > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Encerrando.")
            break

        if not query:
            continue
        if query.lower() in ("sair", "quit", "exit", "q"):
            print("  Encerrando.")
            break

        # Permitir selecao de exemplo por numero
        if query.isdigit() and 1 <= int(query) <= len(examples):
            query = examples[int(query) - 1]
            print(f"  > {query}")

        print()
        result = run_pipeline(
            query,
            progress=_progress_callback,
        )
        print(_format_output(result))

        # Salvar automaticamente
        outputs_dir = app_config.OUTPUTS_DIR
        outputs_dir.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256(query.encode()).hexdigest()[:12]
        out_path = outputs_dir / f"{h}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))
        print(f"  JSON salvo em: {out_path}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scientific Evidence Engine V2",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python -m app.main --query "Efficiency of the Haber-Bosch process"
  python -m app.main --interactive
  python -m app.main --query "..." --top_papers 15 --verbose
  python -m app.main --query "..." --export resultado.json --skip_download
        """,
    )
    parser.add_argument("--query", type=str, help="Pergunta do usuario")
    parser.add_argument("--interactive", "-i", action="store_true", help="Modo interativo (loop de perguntas)")
    parser.add_argument("--top_papers", type=int, default=None, help=f"Max artigos (default: {app_config.TOP_PAPERS_DEFAULT})")
    parser.add_argument("--top_chunks", type=int, default=None, help=f"Max chunks (default: {app_config.TOP_CHUNKS_DEFAULT})")
    parser.add_argument("--skip_download", action="store_true", help="Usar apenas cache local (sem Scopus)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Mostrar quotes completos")
    parser.add_argument("--export", type=str, help="Exportar resultado para arquivo JSON")
    parser.add_argument("--quiet", "-q", action="store_true", help="Sem output de progresso")

    args = parser.parse_args()

    if args.interactive:
        _run_interactive()
        return

    if not args.query:
        parser.print_help()
        print("\n  Dica: use --interactive para modo interativo.")
        sys.exit(0)

    top_papers = args.top_papers or app_config.TOP_PAPERS_DEFAULT
    top_chunks = args.top_chunks or app_config.TOP_CHUNKS_DEFAULT
    progress = None if args.quiet else _progress_callback

    if not args.quiet:
        print(f"\n  Query: {args.query}")
        print()

    result = run_pipeline(
        args.query,
        top_papers=top_papers,
        top_chunks=top_chunks,
        skip_download=args.skip_download,
        progress=progress,
    )

    print(_format_output(result, verbose=args.verbose))

    # Salvar JSON
    outputs_dir = app_config.OUTPUTS_DIR
    outputs_dir.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(args.query.encode()).hexdigest()[:12]
    out_path = outputs_dir / f"{h}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(result.model_dump_json(indent=2))
    print(f"  JSON salvo em: {out_path}")

    # Exportar se solicitado
    if args.export:
        export_path = Path(args.export)
        with open(export_path, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))
        print(f"  Exportado para: {export_path}")


if __name__ == "__main__":
    main()
