#!/usr/bin/env python3
"""
UI com Tkinter — V2: barra de progresso, painel de configuracoes,
exportacao de resultados, historico navegavel, e layout melhorado.
"""
import json
import os
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

# Garante que app seja encontrado
_engine = Path(__file__).resolve().parent
if str(_engine) not in sys.path:
    sys.path.insert(0, str(_engine))

try:
    from dotenv import load_dotenv
    load_dotenv(_engine / ".env")
    load_dotenv(_engine.parent / ".env")
    load_dotenv()
except ImportError:
    pass

from app import config as app_config
from app.pipeline import run_pipeline

HISTORY_FILE = None


def _format_result(result) -> str:
    """Formata CanonicalOutput para texto legivel."""
    lines = ["RESPOSTA:", result.answer, ""]
    if result.evidence:
        lines.append(f"EVIDENCIAS ({len(result.evidence)}):")
        for i, e in enumerate(result.evidence, 1):
            lines.append(f"\n  [{i}] {e.authors}, {e.year}")
            lines.append(f"      DOI: {e.doi}")
            lines.append(f"      Valor: {e.value}")
            quote_short = (e.quote[:150] + "...") if len(e.quote) > 150 else e.quote
            lines.append(f"      Quote: \"{quote_short}\"")
    if result.conflicts:
        lines.append("\nCONFLITOS:")
        for c in result.conflicts:
            lines.append(f"  {c.summary}")
            for it in c.items:
                lines.append(f"    - {it.doi} ({it.year}): {it.value}")
    return "\n".join(lines)


def _result_to_dict(result) -> dict:
    return {
        "answer": result.answer,
        "evidence": [
            {"quote": e.quote, "doi": e.doi, "authors": e.authors, "year": e.year, "value": e.value}
            for e in result.evidence
        ],
        "conflicts": [
            {"summary": c.summary, "items": [{"doi": i.doi, "year": i.year, "value": i.value} for i in c.items]}
            for c in result.conflicts
        ],
    }


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Scientific Evidence Engine V2")
        self.root.geometry("850x700")
        self.root.minsize(600, 500)
        self.last_result = None
        self.last_query = None
        self._build_ui()

    def _build_ui(self):
        # Menu
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Exportar resultado (JSON)...", command=self._export_json)
        file_menu.add_command(label="Exportar resultado (TXT)...", command=self._export_txt)
        file_menu.add_separator()
        file_menu.add_command(label="Abrir pasta de dados", command=self._open_data_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Sair", command=self.root.quit)
        menubar.add_cascade(label="Arquivo", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Sobre", command=self._show_about)
        menubar.add_cascade(label="Ajuda", menu=help_menu)
        self.root.config(menu=menubar)

        # Frame principal
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- Pergunta ---
        ttk.Label(main_frame, text="Sua pergunta:", font=("", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))
        query_frame = ttk.Frame(main_frame)
        query_frame.pack(fill=tk.X, pady=(0, 8))
        self.query_text = scrolledtext.ScrolledText(query_frame, height=3, wrap=tk.WORD, font=("", 11))
        self.query_text.pack(fill=tk.X)
        self.query_text.insert(tk.END, "Me de o parametro Efficiency of the Haber-Bosch process de acordo com referencias")
        self.query_text.focus()

        # Exemplos rapidos
        examples_frame = ttk.Frame(main_frame)
        examples_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(examples_frame, text="Exemplos:", font=("", 9)).pack(side=tk.LEFT, padx=(0, 4))
        examples = [
            "Efficiency of Haber-Bosch",
            "Fischer-Tropsch conversion",
            "Claus process temperature",
        ]
        for ex in examples:
            btn = ttk.Button(
                examples_frame, text=ex,
                command=lambda e=ex: self._set_query(f"Me de o parametro {e} de acordo com referencias"),
            )
            btn.pack(side=tk.LEFT, padx=2)

        # --- Configuracoes inline ---
        config_frame = ttk.LabelFrame(main_frame, text="Configuracoes", padding=5)
        config_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(config_frame, text="Max artigos:").pack(side=tk.LEFT, padx=(0, 4))
        self.papers_var = tk.IntVar(value=app_config.TOP_PAPERS_DEFAULT)
        ttk.Spinbox(config_frame, from_=1, to=50, textvariable=self.papers_var, width=4).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(config_frame, text="Max chunks:").pack(side=tk.LEFT, padx=(0, 4))
        self.chunks_var = tk.IntVar(value=app_config.TOP_CHUNKS_DEFAULT)
        ttk.Spinbox(config_frame, from_=10, to=200, textvariable=self.chunks_var, width=5).pack(side=tk.LEFT, padx=(0, 12))

        self.skip_download_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="Usar apenas cache local", variable=self.skip_download_var).pack(side=tk.LEFT, padx=(0, 12))

        self.save_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(config_frame, text="Salvar no historico", variable=self.save_var).pack(side=tk.LEFT)

        # --- Botoes ---
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 8))
        self.btn_ask = ttk.Button(btn_frame, text="Pesquisar", command=self._on_ask)
        self.btn_ask.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_clear = ttk.Button(btn_frame, text="Limpar", command=self._clear_output)
        self.btn_clear.pack(side=tk.LEFT, padx=(0, 8))
        self.status_label = ttk.Label(btn_frame, text="Pronto.", font=("", 9))
        self.status_label.pack(side=tk.LEFT, padx=8)

        # --- Barra de progresso ---
        self.progress = ttk.Progressbar(main_frame, mode="indeterminate", length=200)
        self.progress.pack(fill=tk.X, pady=(0, 8))

        # --- Resultado ---
        ttk.Label(main_frame, text="Resultado:", font=("", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))
        self.output_text = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, font=("Courier", 10), state=tk.NORMAL)
        self.output_text.pack(fill=tk.BOTH, expand=True)
        self.output_text.insert(tk.END, "Digite uma pergunta e clique em Pesquisar.")

        # Bind Enter key
        self.root.bind("<Return>", lambda e: self._on_ask() if e.state == 0 else None)

    def _set_query(self, text: str):
        self.query_text.delete("1.0", tk.END)
        self.query_text.insert(tk.END, text)

    def _clear_output(self):
        self.output_text.delete("1.0", tk.END)
        self.status_label.config(text="Pronto.")

    def _progress_callback(self, stage: str, message: str):
        """Callback de progresso (chamado do pipeline em thread)."""
        self.root.after(0, lambda: self.status_label.config(text=message))

    def _on_ask(self):
        query = self.query_text.get("1.0", tk.END).strip()
        if not query:
            self.output_text.delete("1.0", tk.END)
            self.output_text.insert(tk.END, "Digite uma pergunta.")
            return

        def do_run():
            self.btn_ask.config(state=tk.DISABLED)
            self.progress.start(10)
            self.output_text.delete("1.0", tk.END)
            self.output_text.insert(tk.END, "Processando...\n")
            try:
                result = run_pipeline(
                    query,
                    top_papers=self.papers_var.get(),
                    top_chunks=self.chunks_var.get(),
                    skip_download=self.skip_download_var.get(),
                    progress=self._progress_callback,
                )
                self.last_result = result
                self.last_query = query
                text = _format_result(result)
                self.root.after(0, lambda: self._show_result(text))
                if self.save_var.get():
                    self._save_to_history(query, result)
            except Exception as e:
                self.root.after(0, lambda: self._show_error(str(e)))
            finally:
                self.root.after(0, lambda: self.btn_ask.config(state=tk.NORMAL))
                self.root.after(0, self.progress.stop)

        threading.Thread(target=do_run, daemon=True).start()

    def _show_result(self, text: str):
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, text)
        self.status_label.config(text="Pronto.")

    def _show_error(self, error: str):
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, f"Erro: {error}")
        self.status_label.config(text="Erro.")

    def _save_to_history(self, query: str, result):
        if not HISTORY_FILE:
            return
        app_config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        record = {
            "timestamp": datetime.now().isoformat(),
            "query": query,
            "result": _result_to_dict(result),
        }
        with open(HISTORY_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _export_json(self):
        if not self.last_result:
            messagebox.showinfo("Exportar", "Nenhum resultado para exportar. Execute uma pesquisa primeiro.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Todos", "*.*")],
            initialfile="resultado.json",
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.last_result.model_dump_json(indent=2))
            self.status_label.config(text=f"Exportado: {Path(path).name}")

    def _export_txt(self):
        if not self.last_result:
            messagebox.showinfo("Exportar", "Nenhum resultado para exportar. Execute uma pesquisa primeiro.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Texto", "*.txt"), ("Todos", "*.*")],
            initialfile="resultado.txt",
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(_format_result(self.last_result))
            self.status_label.config(text=f"Exportado: {Path(path).name}")

    def _open_data_folder(self):
        import subprocess
        folder = app_config.OUTPUTS_DIR.resolve()
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.run(["open", folder], check=False)
        else:
            subprocess.run(["xdg-open", folder], check=False)

    def _show_about(self):
        messagebox.showinfo(
            "Sobre",
            "Scientific Evidence Engine V2\n\n"
            "Motor de busca de evidencias cientificas.\n"
            "Busca artigos na Scopus, extrai evidencias numéricas\n"
            "de PDFs e detecta conflitos entre estudos."
        )


def main():
    global HISTORY_FILE
    HISTORY_FILE = app_config.OUTPUTS_DIR / "history.jsonl"

    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
