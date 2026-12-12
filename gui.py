from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path
from tkinter import END, EXTENDED, BooleanVar, Listbox, StringVar, Tk, filedialog, messagebox, ttk

from config import load_config, resource_path, save_output_dir


ConversionFn = Callable[[str | Path, str, str | None], Path]


MODE_LABELS = {
    "Automatica": "auto",
    "Word DOCX": "docx",
    "PDF automatico": "pdf",
    "PDF por OCR": "pdf_ocr",
    "Imagem por OCR": "image",
    "HTML / pagina salva": "html",
    "Excel / planilha": "excel",
}


SUPPORTED_FILETYPES = [
    ("Arquivos suportados", "*.docx *.doc *.rtf *.odt *.pptx *.epub *.msg *.eml *.pdf *.xlsx *.xlsm *.xltx *.xltm *.xls *.csv *.tsv *.html *.htm *.xhtml *.mhtml *.mht *.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp *.gif"),
    ("Excel e planilhas", "*.xlsx *.xlsm *.xltx *.xltm *.xls *.csv *.tsv"),
    ("HTML e similares", "*.html *.htm *.xhtml *.mhtml *.mht"),
    ("Todos os arquivos", "*.*"),
]


def run_gui(convert_file: ConversionFn) -> None:
    window = _create_window()
    window.title("Conversor Markdown")
    _set_window_icon(window)
    window.geometry("760x500")
    window.minsize(680, 420)

    mode_var = StringVar(value="Automatica")
    open_after_var = BooleanVar(value=False)
    status_var = StringVar(value="Arraste arquivos para a lista ou use Adicionar.")
    output_var = StringVar(value="")
    destination_var = StringVar(value=_destination_label(load_config().output_dir))
    last_outputs: list[Path] = []

    root = ttk.Frame(window, padding=18)
    root.pack(fill="both", expand=True)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(2, weight=1)

    top = ttk.Frame(root)
    top.grid(row=0, column=0, sticky="ew")
    top.columnconfigure(1, weight=1)

    ttk.Label(top, text="Conversao").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=6)
    mode_box = ttk.Combobox(
        top,
        textvariable=mode_var,
        values=list(MODE_LABELS.keys()),
        state="readonly",
    )
    mode_box.grid(row=0, column=1, sticky="ew", pady=6)
    ttk.Checkbutton(
        top,
        text="Abrir Markdown depois",
        variable=open_after_var,
    ).grid(row=0, column=2, sticky="e", padx=(14, 0), pady=6)

    destination_frame = ttk.Frame(root)
    destination_frame.grid(row=1, column=0, sticky="ew", pady=(8, 0))
    destination_frame.columnconfigure(1, weight=1)
    ttk.Label(destination_frame, text="Destino").grid(row=0, column=0, sticky="w", padx=(0, 10))
    ttk.Label(destination_frame, textvariable=destination_var, anchor="w").grid(
        row=0, column=1, sticky="ew"
    )
    destination_buttons = ttk.Frame(destination_frame)
    destination_buttons.grid(row=0, column=2, sticky="e", padx=(10, 0))
    ttk.Button(
        destination_buttons,
        text="Escolher pasta",
        command=lambda: _choose_destination(destination_var),
    ).pack(side="left")
    ttk.Button(
        destination_buttons,
        text="Pasta de origem",
        command=lambda: _reset_destination(destination_var),
    ).pack(side="left", padx=(8, 0))

    list_frame = ttk.LabelFrame(root, text="Arquivos")
    list_frame.grid(row=2, column=0, sticky="nsew", pady=(10, 8))
    list_frame.columnconfigure(0, weight=1)
    list_frame.rowconfigure(0, weight=1)

    file_list = Listbox(list_frame, selectmode=EXTENDED)
    file_list.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
    scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=file_list.yview)
    scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)
    file_list.configure(yscrollcommand=scrollbar.set)

    _enable_drag_drop(window, file_list, status_var)

    buttons = ttk.Frame(root)
    buttons.grid(row=3, column=0, sticky="ew", pady=(4, 8))
    convert_button = ttk.Button(
        buttons,
        text="Converter",
        command=lambda: _convert_async(
            convert_file,
            file_list,
            mode_var,
            load_config().output_dir,
            open_after_var,
            status_var,
            output_var,
            last_outputs,
            convert_button,
            window,
        ),
    )
    convert_button.pack(side="left")
    ttk.Button(buttons, text="Adicionar", command=lambda: _choose_files(file_list)).pack(
        side="left", padx=(10, 0)
    )
    ttk.Button(buttons, text="Remover", command=lambda: _remove_selected(file_list)).pack(
        side="left", padx=(10, 0)
    )
    ttk.Button(buttons, text="Limpar", command=lambda: file_list.delete(0, END)).pack(
        side="left", padx=(10, 0)
    )
    ttk.Button(buttons, text="Abrir pasta", command=lambda: _open_output_folder(last_outputs)).pack(
        side="right"
    )

    ttk.Separator(root).grid(row=4, column=0, sticky="ew", pady=8)
    ttk.Label(root, textvariable=status_var, wraplength=700).grid(row=5, column=0, sticky="ew", pady=4)
    ttk.Label(root, textvariable=output_var, wraplength=700).grid(row=6, column=0, sticky="ew", pady=4)

    window.mainloop()


def _create_window() -> Tk:
    try:
        from tkinterdnd2 import TkinterDnD

        return TkinterDnD.Tk()
    except Exception:
        return Tk()


def _set_window_icon(window: Tk) -> None:
    icon_path = resource_path("resources", "icon.ico")
    if not icon_path.exists():
        icon_path = Path(__file__).resolve().parent / "resources" / "icon.ico"
    try:
        if icon_path.exists():
            window.iconbitmap(str(icon_path))
    except Exception:
        return


def _enable_drag_drop(window: Tk, file_list: Listbox, status_var: StringVar) -> None:
    if _enable_tkinterdnd2(window, file_list, status_var):
        return
    _enable_windnd(window, file_list, status_var)


def _enable_tkinterdnd2(window: Tk, file_list: Listbox, status_var: StringVar) -> bool:
    try:
        from tkinterdnd2 import DND_FILES
    except Exception:
        return False

    def dropped(event: object) -> None:
        data = getattr(event, "data", "")
        paths = [str(Path(path)) for path in window.tk.splitlist(data)]
        _add_paths(file_list, paths)
        status_var.set(f"{len(paths)} arquivo(s) adicionado(s).")

    try:
        for widget in (window, file_list):
            widget.drop_target_register(DND_FILES)  # type: ignore[attr-defined]
            widget.dnd_bind("<<Drop>>", dropped)  # type: ignore[attr-defined]
        status_var.set("Arraste arquivos para a lista ou use Adicionar.")
        return True
    except Exception:
        return False


def _enable_windnd(window: Tk, file_list: Listbox, status_var: StringVar) -> None:
    try:
        import windnd
    except Exception:
        status_var.set("Arraste arquivos indisponivel; use o botao Adicionar.")
        return

    def dropped(files: list[bytes | str]) -> None:
        paths = [_decode_drop_path(item) for item in files]
        _add_paths(file_list, paths)
        status_var.set(f"{len(paths)} arquivo(s) adicionado(s).")

    try:
        window.update_idletasks()
        windnd.hook_dropfiles(window, func=dropped, force_unicode=True)
        windnd.hook_dropfiles(file_list, func=dropped, force_unicode=True)
        status_var.set("Arraste arquivos para a lista ou use Adicionar.")
    except Exception:
        status_var.set("Arraste arquivos indisponivel; use o botao Adicionar.")


def _decode_drop_path(value: bytes | str) -> str:
    if isinstance(value, str):
        return value
    for encoding in ("utf-8", "mbcs"):
        try:
            return value.decode(encoding)
        except UnicodeDecodeError:
            continue
    return value.decode(errors="ignore")


def _choose_files(file_list: Listbox) -> None:
    selected = filedialog.askopenfilenames(
        title="Escolha os arquivos",
        filetypes=SUPPORTED_FILETYPES,
    )
    _add_paths(file_list, selected)


def _destination_label(output_dir: str) -> str:
    return output_dir if output_dir else "Pasta do arquivo de origem (padrão)"


def _choose_destination(destination_var: StringVar) -> None:
    current_dir = load_config().output_dir
    selected = filedialog.askdirectory(
        title="Escolha a pasta para salvar os Markdown",
        initialdir=current_dir or str(Path.home()),
    )
    if selected:
        save_output_dir(selected)
        destination_var.set(_destination_label(selected))


def _reset_destination(destination_var: StringVar) -> None:
    save_output_dir("")
    destination_var.set(_destination_label(""))


def _add_paths(file_list: Listbox, paths: list[str] | tuple[str, ...]) -> None:
    existing = set(file_list.get(0, END))
    for path in paths:
        normalized = str(Path(path))
        if normalized not in existing and Path(normalized).is_file():
            file_list.insert(END, normalized)
            existing.add(normalized)


def _remove_selected(file_list: Listbox) -> None:
    for index in reversed(file_list.curselection()):
        file_list.delete(index)


def _convert_async(
    convert_file: ConversionFn,
    file_list: Listbox,
    mode_var: StringVar,
    output_dir: str,
    open_after_var: BooleanVar,
    status_var: StringVar,
    output_var: StringVar,
    last_outputs: list[Path],
    convert_button: ttk.Button,
    window: Tk,
) -> None:
    input_paths = list(file_list.get(0, END))
    mode = MODE_LABELS[mode_var.get()]
    open_after = open_after_var.get()
    if not input_paths:
        messagebox.showwarning("Arquivo necessario", "Adicione um ou mais arquivos para converter.")
        return

    convert_button.state(["disabled"])
    status_var.set("Convertendo...")
    output_var.set("")
    last_outputs.clear()

    def worker() -> None:
        outputs: list[Path] = []
        errors: list[str] = []
        total = len(input_paths)
        for index, input_path in enumerate(input_paths, start=1):
            window.after(0, lambda i=index, t=total: status_var.set(f"Convertendo {i}/{t}..."))
            try:
                output_path = convert_file(input_path, mode, output_dir)
                outputs.append(output_path)
                if open_after:
                    os.startfile(output_path)  # type: ignore[attr-defined]
            except Exception as exc:
                errors.append(f"{Path(input_path).name}: {exc}")

        def finish() -> None:
            last_outputs.extend(outputs)
            convert_button.state(["!disabled"])
            if errors:
                status_var.set(f"Concluido com {len(errors)} erro(s).")
                output_var.set(_format_outputs(outputs))
                messagebox.showerror("Falhas na conversao", "\n".join(errors[:8]))
            else:
                status_var.set(f"Concluido. {len(outputs)} arquivo(s) convertido(s).")
                output_var.set(_format_outputs(outputs))
                messagebox.showinfo("Markdown gerado", f"{len(outputs)} arquivo(s) convertido(s).")

        window.after(0, finish)

    threading.Thread(target=worker, daemon=True).start()


def _format_outputs(outputs: list[Path]) -> str:
    if not outputs:
        return ""
    if len(outputs) == 1:
        return str(outputs[0])
    return "\n".join(str(path) for path in outputs[-5:])


def _open_output_folder(last_outputs: list[Path]) -> None:
    if not last_outputs:
        messagebox.showinfo("Sem arquivo", "Nenhum Markdown foi gerado ainda.")
        return
    os.startfile(last_outputs[-1].parent)  # type: ignore[attr-defined]
