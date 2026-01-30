"""CLI entrypoint — Etapa 14: pipeline completo, print humano, JSON em ./data/outputs/<hash_query>.json."""
import argparse
import hashlib
from pathlib import Path

from app import config as app_config
from app.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="Scientific Evidence Engine V1")
    parser.add_argument("--query", type=str, help="Pergunta do usuário (ex: parâmetro X de acordo com referências)")
    parser.add_argument("--top_papers", type=int, default=None, help="Máximo de artigos para baixar (default: 8)")
    parser.add_argument("--top_chunks", type=int, default=None, help="Máximo de chunks para recuperar (default: 40)")
    parser.add_argument("--skip_download", action="store_true", help="Não buscar Scopus nem baixar PDFs; usar só cache local")
    args = parser.parse_args()
    if args.query:
        top_papers = args.top_papers if args.top_papers is not None else app_config.TOP_PAPERS_DEFAULT
        top_chunks = args.top_chunks if args.top_chunks is not None else app_config.TOP_CHUNKS_DEFAULT
        result = run_pipeline(
            args.query,
            top_papers=top_papers,
            top_chunks=top_chunks,
            skip_download=args.skip_download,
        )
        print("Resposta:", result.answer)
        print("\nEvidências (trechos literais):")
        for e in result.evidence:
            quote_short = (e.quote[:80] + "...") if len(e.quote) > 80 else e.quote
            print(f"  ({e.authors}, {e.year} — DOI: {e.doi}) \"{quote_short}\"")
        if result.conflicts:
            print("\nConflitos (se houver):")
            for c in result.conflicts:
                print(" ", c.summary)
        outputs_dir = Path(app_config.OUTPUTS_DIR)
        outputs_dir.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256(args.query.encode()).hexdigest()[:12]
        out_path = outputs_dir / f"{h}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(result.json())
        print(f"\nJSON salvo em: {out_path}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
