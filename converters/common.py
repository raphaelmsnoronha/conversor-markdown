from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass

ProgressFn = Callable[[str], None]


class ConversionCancelled(Exception):
    """Conversão interrompida a pedido do usuário."""


@dataclass(frozen=True)
class ConversionResult:
    markdown: str
    method: str
    used_ocr: bool = False
    pages: int = 0  # 0 = não se aplica
    warnings: tuple[str, ...] = ()
    failed_pages: tuple[int, ...] = ()


def check_cancel(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise ConversionCancelled("Conversão cancelada.")


def report(progress: ProgressFn | None, message: str) -> None:
    if progress is not None:
        try:
            progress(message)
        except Exception:
            pass
