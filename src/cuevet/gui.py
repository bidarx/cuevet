"""Lightweight dark-mode Tkinter GUI for cuevet (decoupled from CLI)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cuevet import __version__
from cuevet.subtitles import (
    Cue,
    format_preview,
    lint_cues,
    load_subtitles_with_encoding,
    render_srt,
    render_vtt,
    transform_cues,
)


def launch_gui(initial_file: str | None = None) -> int:
    root = tk.Tk()
    root.title(f"cuevet v{__version__} — Subtitle Linter & Converter")
    root.geometry("920x600")
    root.configure(bg="#0d1117")

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background="#0d1117", foreground="#e6edf3", fieldbackground="#161b22")
    style.configure("TButton", background="#21262d", foreground="#e6edf3", padding=6)

    file_var = tk.StringVar(value=initial_file or "")
    shift_var = tk.StringVar(value="0")
    fix_ov_var = tk.BooleanVar(value=True)
    fmt_var = tk.StringVar(value="vtt")
    status_var = tk.StringVar(value="Open an .srt or .vtt file to lint, preview, and convert safely.")
    state: dict[str, list[Cue]] = {"cues": []}

    top = ttk.Frame(root, padding=10)
    top.pack(fill=tk.X)
    ttk.Label(top, text="Subtitle:").pack(side=tk.LEFT)
    ttk.Entry(top, textvariable=file_var, width=48).pack(side=tk.LEFT, padx=6, fill=tk.X, expand=True)

    def open_file() -> None:
        chosen = filedialog.askopenfilename(filetypes=[("Subtitles", "*.srt *.vtt"), ("All", "*.*")])
        if chosen:
            file_var.set(chosen)
            inspect_file()

    ttk.Button(top, text="Open...", command=open_file).pack(side=tk.LEFT, padx=2)
    ttk.Label(top, text="Shift(ms):").pack(side=tk.LEFT, padx=(8, 2))
    ttk.Entry(top, textvariable=shift_var, width=7).pack(side=tk.LEFT)
    ttk.Checkbutton(top, text="Fix overlaps", variable=fix_ov_var).pack(side=tk.LEFT, padx=6)
    ttk.Combobox(top, textvariable=fmt_var, values=["srt", "vtt"], width=5, state="readonly").pack(side=tk.LEFT)

    output = tk.Text(
        root,
        bg="#161b22",
        fg="#e6edf3",
        font=("Consolas", 10),
        wrap=tk.WORD,
        relief=tk.FLAT,
        padx=10,
        pady=10,
    )
    output.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

    def inspect_file() -> None:
        p = file_var.get().strip()
        if not p:
            return
        try:
            cues, enc = load_subtitles_with_encoding(p)
        except Exception as exc:
            messagebox.showerror("Load error", str(exc))
            return
        state["cues"] = cues
        issues = lint_cues(cues)
        lines = [f"Loaded {len(cues)} cue(s) | Detected encoding: {enc}", ""]
        if issues:
            lines.append(f"Lint Issues ({len(issues)}):")
            for i in issues:
                lines.append(f"  {i.severity.upper():<7} {i.rule_id} cue #{i.cue_index} — {i.message}")
            lines.append("")
        else:
            lines.append("Lint: PASS (0 issues)\n")
        lines.append("Preview:")
        lines.append(format_preview(cues, limit=30))
        output.delete("1.0", tk.END)
        output.insert("1.0", "\n".join(lines))
        status_var.set(f"{len(cues)} cue(s), {len(issues)} issue(s), encoding={enc}")

    def export_file() -> None:
        if not state["cues"]:
            return
        try:
            shift_ms = int(shift_var.get().strip() or "0")
        except ValueError:
            messagebox.showerror("Invalid shift", "Shift(ms) must be an integer.")
            return
        ext = f".{fmt_var.get()}"
        out = filedialog.asksaveasfilename(defaultextension=ext, filetypes=[("Subtitle", f"*{ext}")])
        if not out:
            return
        if file_var.get() and Path(out).resolve() == Path(file_var.get()).resolve():
            messagebox.showerror("Protected Original", "Please choose a different filename so the original file is preserved.")
            return
        transformed = transform_cues(state["cues"], shift_ms=shift_ms, fix_overlaps=fix_ov_var.get())
        rendered = render_vtt(transformed) if fmt_var.get() == "vtt" else render_srt(transformed)
        Path(out).write_text(rendered, encoding="utf-8")
        status_var.set(f"Exported {len(transformed)} cue(s) as UTF-8 {fmt_var.get().upper()} to {out}")

    def copy_preview() -> None:
        root.clipboard_clear()
        root.clipboard_append(output.get("1.0", tk.END))
        status_var.set("Copied preview to clipboard.")

    bottom = ttk.Frame(root, padding=10)
    bottom.pack(fill=tk.X)
    ttk.Label(bottom, textvariable=status_var).pack(side=tk.LEFT)
    ttk.Button(bottom, text="Export UTF-8...", command=export_file).pack(side=tk.RIGHT, padx=4)
    ttk.Button(bottom, text="Copy", command=copy_preview).pack(side=tk.RIGHT, padx=4)
    ttk.Button(bottom, text="Inspect", command=inspect_file).pack(side=tk.RIGHT, padx=4)

    if initial_file:
        inspect_file()
    root.mainloop()
    return 0
