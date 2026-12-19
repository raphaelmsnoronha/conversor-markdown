"""Estimativa de tempo restante das conversões (só cálculo local, sem IA)."""
from __future__ import annotations

import re
from pathlib import Path

# "OCR: página 12 de 80" (mensagem de progresso do OCR interno dos PDFs)
_PAGE_PROGRESS = re.compile(r"p[aá]gina\s+(\d+)\s+de\s+(\d+)", re.IGNORECASE)

MIN_ELAPSED = 3.0  # segundos antes de arriscar uma estimativa


def work_units(path: Path) -> int:
    """Peso do arquivo no lote: páginas para PDF, 1 para o resto."""
    if path.suffix.lower() != ".pdf":
        return 1
    try:
        import fitz

        with fitz.open(path) as document:
            return max(1, document.page_count)
    except Exception:
        return 1


def page_progress(message: str) -> tuple[int, int] | None:
    """(páginas feitas, páginas do OCR), lidas da mensagem de progresso; None se não houver."""
    match = _PAGE_PROGRESS.search(message or "")
    if not match:
        return None
    done, total = int(match.group(1)), int(match.group(2))
    if total <= 0:
        return None
    return min(done, total), total


def page_fraction(message: str) -> float | None:
    """Fração já feita do OCR, lida da mensagem de progresso; None se não houver."""
    progress = page_progress(message)
    return None if progress is None else progress[0] / progress[1]


def file_units_done(weight: int, ocr_done: int, ocr_total: int) -> float:
    """Quanto do arquivo já foi feito no lote. As páginas digitais são lidas antes do OCR,
    então, com o OCR em andamento, só faltam as páginas escaneadas que ainda não saíram."""
    ocr_total = min(ocr_total, weight)
    return max(0, weight - ocr_total) + min(ocr_done, ocr_total)


def remaining_seconds(elapsed: float, done: float, total: float) -> float | None:
    """Tempo que falta, supondo o mesmo ritmo médio até agora."""
    if elapsed < MIN_ELAPSED or done <= 0 or total <= 0:
        return None
    if done >= total:
        return 0.0
    return elapsed / done * (total - done)


def format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h{minutes:02d}min"
    return f"{minutes:02d}:{secs:02d}"
