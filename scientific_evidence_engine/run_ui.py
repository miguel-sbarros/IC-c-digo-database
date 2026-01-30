#!/usr/bin/env python3
"""
UI simples com Tkinter: digite a pergunta, obtenha a resposta estruturada,
opção de salvar no histórico.

Rode: cd scientific_evidence_engine && python run_ui.py
"""
import json
import os
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import scrolledtext, ttk

# Garante que app seja encontrado
_engine = Path(__file__).resolve().parent
if str(_engine) not in sys.path:
    sys.path.insert(0, str(_engine))

# Carrega .env antes de importar app
try:
    from dotenv import load_dotenv
    load_dotenv(_engine / ".env")
    load_dotenv(_engine.parent / ".env")
    load_dotenv()
except ImportError:
    pass

from app import config as app_config
from app.pipeline import run_pipeline

HISTORY_FILE = None  # definido em main()


def _format_result(result):
    """Formata CanonicalOutput para texto legível."""
    lines = ["Resposta:", result.answer, ""]
    lines.append("Evidências (trechos literais):")
    for e in result.evidence:
        quote_short = (e.quote[:80] + "...") if len(e.quote) > 80 else e.quote
        lines.append(f"  ({e.authors}, {e.year} — DOI: {e.doi})")
        lines.append(f"    \"{quote_short}\"")
    if result.conflicts:
        lines.append("")
        lines.append("Conflitos:")
        for c in result.conflicts:
            lines.append(f"  {c.summary}")
            for it in c.items:
                lines.append(f"    DOI {it.doi} ({it.year}): {it.value}")
    return "\n".join(lines)


def _result_to_dict(result):
    """Converte resultado para dict (para salvar em JSON)."""
    return {
        "answer": result.answer,
        "evidence": [{"quote": e.quote, "doi": e.doi, "authors": e.authors, "year": e.year, "value": e.value} for e in result.evidence],
        "conflicts": [{"summary": c.summary, "items": [{"doi": i.doi, "year": i.year, "value": i.value} for i in c.items]} for c in result.conflicts],
    }


def _save_to_history(query: str, result, save_flag: bool, status_label: tk.Label = None):
    """Append query + resultado ao arquivo de histórico (JSONL)."""
    if not save_flag or not HISTORY_FILE:
        return
    app_config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now().isoformat(),
        "query": query,
        "result": _result_to_dict(result),
    }
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    if status_label:
        status_label.config(text=f"Salvo em {HISTORY_FILE.name}")


def run_query(query: str, output_widget: scrolledtext.ScrolledText, save_var: tk.BooleanVar, status_label: tk.Label, btn: tk.Widget):
    """Executa o pipeline e atualiza a UI (em thread para não travar)."""
    if not query.strip():
        output_widget.delete("1.0", tk.END)
        output_widget.insert(tk.END, "Digite uma pergunta.")
        return

    def do_run():
        btn.config(state=tk.DISABLED)
        status_label.config(text="Buscando... aguarde.")
        output_widget.delete("1.0", tk.END)
        output_widget.insert(tk.END, "Processando...\n")
        try:
            result = run_pipeline(
                query.strip(),
                top_papers=app_config.TOP_PAPERS_DEFAULT,
                top_chunks=app_config.TOP_CHUNKS_DEFAULT,
                pdf_dir=app_config.PDF_DIR,
                metadata_path=app_config.METADATA_DIR / "papers.jsonl",
                api_key_elsevier=(app_config.ELSEVIER_API_KEY or "").strip() or None,
                skip_download=False,
            )
            text = _format_result(result)
            output_widget.delete("1.0", tk.END)
            output_widget.insert(tk.END, text)
            _save_to_history(query.strip(), result, save_var.get(), status_label)
            if not save_var.get():
                status_label.config(text="Pronto.")
        except Exception as e:
            output_widget.delete("1.0", tk.END)
            output_widget.insert(tk.END, f"Erro: {e}")
            status_label.config(text="Erro.")
        finally:
            btn.config(state=tk.NORMAL)

    threading.Thread(target=do_run, daemon=True).start()


def main():
    global HISTORY_FILE
    HISTORY_FILE = app_config.OUTPUTS_DIR / "history.jsonl"

    root = tk.Tk()
    root.title("Scientific Evidence Engine — V1")
    root.geometry("700x550")
    root.minsize(500, 400)

    # Pergunta
    ttk.Label(root, text="Sua pergunta:", font=("", 10, "bold")).pack(anchor=tk.W, padx=8, pady=(8, 2))
    query_frame = ttk.Frame(root)
    query_frame.pack(fill=tk.X, padx=8, pady=4)
    query_text = scrolledtext.ScrolledText(query_frame, height=3, wrap=tk.WORD, font=("", 11))
    query_text.pack(fill=tk.X)
    query_text.insert(tk.END, "Me dê o parâmetro Efficiency of the Haber-Bosch process de acordo com referências")
    query_text.focus()

    # Botão e opção de histórico
    opt_frame = ttk.Frame(root)
    opt_frame.pack(fill=tk.X, padx=8, pady=4)
    save_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(opt_frame, text="Salvar no histórico", variable=save_var).pack(side=tk.LEFT, padx=(0, 12))
    btn_ask = ttk.Button(opt_frame, text="Perguntar")
    btn_ask.pack(side=tk.LEFT)
    status_label = ttk.Label(opt_frame, text="")
    status_label.pack(side=tk.LEFT, padx=12)

    def open_history_folder():
        import subprocess
        folder = app_config.OUTPUTS_DIR.resolve()
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.run(["open", folder], check=False)
        else:
            subprocess.run(["xdg-open", folder], check=False)

    ttk.Button(opt_frame, text="Abrir pasta do histórico", command=open_history_folder).pack(side=tk.LEFT, padx=8)

    # Resposta estruturada
    ttk.Label(root, text="Resposta estruturada:", font=("", 10, "bold")).pack(anchor=tk.W, padx=8, pady=(12, 2))
    output_text = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("", 10), state=tk.NORMAL)
    output_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
    output_text.insert(tk.END, "Digite uma pergunta e clique em Perguntar.")

    def on_ask():
        run_query(query_text.get("1.0", tk.END), output_text, save_var, status_label, btn_ask)

    btn_ask.config(command=on_ask)

    root.mainloop()


if __name__ == "__main__":
    main()
