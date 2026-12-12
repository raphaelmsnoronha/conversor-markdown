from __future__ import annotations

import time
from pathlib import Path

from file_detector import DIALOG_FILETYPES

_EXPLORER_CLASSES = {"CabinetWClass", "ExploreWClass"}
_DESKTOP_CLASSES = {"Progman", "WorkerW"}


def get_selected_file() -> Path | None:
    files = get_selected_files()
    return files[0] if files else None


def get_selected_files() -> list[Path]:
    """Arquivos selecionados no Explorer; se não houver, pergunta ao usuário."""
    foreground = _foreground_class()
    if foreground in _EXPLORER_CLASSES:
        direct = _get_selected_files_from_explorer()
        if direct:
            return direct
    if foreground in _EXPLORER_CLASSES | _DESKTOP_CLASSES:
        # Só envia Ctrl+C quando o foco está no Explorer ou na área de trabalho:
        # em outro programa (Word, navegador) isso mexeria na área de transferência.
        clipboard = _get_selected_file_from_clipboard_fallback()
        if clipboard:
            return [clipboard]
    return _ask_files_manually()


def _foreground_class() -> str:
    try:
        import win32gui

        return win32gui.GetClassName(win32gui.GetForegroundWindow())
    except Exception:
        return ""


def _get_selected_files_from_explorer() -> list[Path]:
    try:
        import pythoncom
        import win32com.client
        import win32gui
    except ImportError:
        return []

    try:
        pythoncom.CoInitialize()  # o atalho global roda em outra thread
        foreground_hwnd = win32gui.GetForegroundWindow()
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            if int(window.HWND) != int(foreground_hwnd):
                continue
            selected_items = window.Document.SelectedItems()
            paths = [Path(selected_items.Item(index).Path) for index in range(selected_items.Count)]
            return [path for path in paths if path.is_file()]
    except Exception:
        return []
    return []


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
        if copied and candidate.is_file():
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


def _ask_files_manually() -> list[Path]:
    try:
        from tkinter import Tk, filedialog
    except Exception:
        return []

    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askopenfilenames(
            title="MD Noronha — selecione os arquivos para converter",
            filetypes=DIALOG_FILETYPES,
        )
        return [Path(item) for item in selected if Path(item).is_file()]
    finally:
        root.destroy()
