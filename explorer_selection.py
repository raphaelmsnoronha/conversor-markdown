from __future__ import annotations

import time
from pathlib import Path


def get_selected_file() -> Path | None:
    direct = _get_selected_file_from_explorer()
    if direct:
        return direct
    clipboard = _get_selected_file_from_clipboard_fallback()
    if clipboard:
        return clipboard
    return _ask_file_manually()


def _get_selected_file_from_explorer() -> Path | None:
    try:
        import win32com.client
        import win32gui
    except ImportError:
        return None

    try:
        foreground_hwnd = win32gui.GetForegroundWindow()
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            if int(window.HWND) != int(foreground_hwnd):
                continue
            selected_items = window.Document.SelectedItems()
            if selected_items.Count == 0:
                return None
            path = Path(selected_items.Item(0).Path)
            return path if path.is_file() else None
    except Exception:
        return None
    return None


def _get_selected_file_from_clipboard_fallback() -> Path | None:
    try:
        import keyboard
        import pyperclip
    except ImportError:
        return None

    try:
        previous_text = pyperclip.paste()
    except Exception:
        previous_text = ""

    try:
        keyboard.send("ctrl+c")
        time.sleep(0.15)
        copied = pyperclip.paste().strip().strip('"')
        candidate = Path(copied)
        if candidate.is_file():
            return candidate
    except Exception:
        return None
    finally:
        try:
            if previous_text:
                pyperclip.copy(previous_text)
        except Exception:
            pass

    return None


def _ask_file_manually() -> Path | None:
    try:
        from tkinter import Tk, filedialog
    except Exception:
        return None

    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askopenfilename(
            title="Selecione um arquivo para converter",
            filetypes=[
                ("Arquivos suportados", "*.docx *.pdf *.xlsx *.xlsm *.xltx *.xltm *.xls *.csv *.tsv *.html *.htm *.xhtml *.mhtml *.mht *.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp *.gif"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if not selected:
            return None
        path = Path(selected)
        return path if path.is_file() else None
    finally:
        root.destroy()
