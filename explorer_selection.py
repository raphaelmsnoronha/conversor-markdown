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
        copied = _get_selected_files_from_clipboard_fallback()
        if copied:
            return copied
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


def _get_selected_files_from_clipboard_fallback() -> list[Path]:
    try:
        import keyboard
        import pywintypes
        import win32clipboard
        import win32con
    except ImportError:
        return []

    try:
        win32clipboard.OpenClipboard()
        try:
            # Materializa uma lista antiga antes de medir a sequência. O Windows
            # pode só atualizar a sequência quando o dono entrega os dados.
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_HDROP):
                win32clipboard.GetClipboardData(win32con.CF_HDROP)
            previous = win32clipboard.GetClipboardSequenceNumber()
        finally:
            win32clipboard.CloseClipboard()
        keyboard.send("ctrl+c")
        deadline = time.monotonic() + 0.6
        while time.monotonic() < deadline:
            try:
                win32clipboard.OpenClipboard()
                try:
                    if win32clipboard.IsClipboardFormatAvailable(win32con.CF_HDROP):
                        paths = win32clipboard.GetClipboardData(win32con.CF_HDROP)
                        if win32clipboard.GetClipboardSequenceNumber() != previous:
                            return [path for item in paths if (path := Path(item)).is_file()]
                finally:
                    win32clipboard.CloseClipboard()
            except pywintypes.error:
                pass  # o Explorer pode ainda estar publicando a seleção
            time.sleep(0.05)
    except Exception:
        return []

    return []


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
            title="Noronha Markdown — selecione os arquivos para converter",
            filetypes=DIALOG_FILETYPES,
        )
        return [Path(item) for item in selected if Path(item).is_file()]
    finally:
        root.destroy()
