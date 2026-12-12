"""PDF -> Markdown.

v2 (12/12/2026):
- PDF digital: pymupdf4llm (mantém títulos, listas e TABELAS em Markdown).
- Páginas escaneadas: OCRmyPDF (endireita, gira, tessdata_best, todas as CPUs) quando instalado;
  senão, OCR interno com deskew e páginas em paralelo.
v3: OCR pode ser cancelado, tem limite de tempo e informa o andamento; cabeçalhos e rodapés
repetidos saem do texto (opcional).
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

import fitz
from PIL import Image

from config import AppConfig
from converters.common import ConversionResult, ProgressFn, check_cancel, report
from converters.ocr import image_to_text, tessdata_env
from converters.processes import run_process
from postprocess import clean_page_furniture, page_heading

logger = logging.getLogger("markdown_converter")


def _workers(config: AppConfig) -> int:
    return config.ocr_workers or max(1, (os.cpu_count() or 2) - 1)


def _pages_needing_ocr(document: fitz.Document, config: AppConfig, force_ocr: bool) -> list[int]:
    if force_ocr:
        return list(range(document.page_count))
    result = []
    for index, page in enumerate(document):
        text = page.get_text("text").strip()
        if not text or (len(text) < config.min_pdf_text_chars and page.get_image_info()):
            result.append(index)
    return result


def _run_ocrmypdf(
    source: Path,
    target: Path,
    config: AppConfig,
    force_ocr: bool,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
    page_count: int = 0,
) -> bool:
    exe = shutil.which("ocrmypdf")
    if not exe or not config.use_ocrmypdf:
        return False
    cmd = [exe, "-l", config.ocr_language, "--rotate-pages", "--deskew",
           "--output-type", "pdf", "--optimize", "0", "--jobs", str(_workers(config) + 1),
           "--force-ocr" if force_ocr else "--skip-text",
           "-q", str(source), str(target)]
    env = {**os.environ, **tessdata_env(config)}
    errors_path = target.with_suffix(".stderr.txt")
    pages = f" de {page_count} página(s)" if page_count else ""

    def on_wait(elapsed: float) -> None:
        report(progress, f"OCR{pages}… {int(elapsed // 60):02d}:{int(elapsed % 60):02d}")

    try:
        with errors_path.open("wb") as errors:
            code = run_process(cmd, env=env, stderr=errors, timeout=config.ocr_timeout_min * 60,
                               cancel=cancel, on_wait=on_wait)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"O OCR passou do limite de {config.ocr_timeout_min} minutos e foi interrompido. "
            "Aumente 'ocr_timeout_min' no config.json ou divida o PDF."
        ) from exc
    if code == 0 and target.exists():
        return True
    try:
        detail = errors_path.read_text(encoding="utf-8", errors="replace").strip()[-1500:]
    except OSError:
        detail = ""
    logger.warning("OCRmyPDF falhou (código %s) em %s; usando o OCR interno. Saída: %s",
                   code, source, detail)
    return False


def _markdown_pages(path: Path) -> list[str]:
    import pymupdf4llm

    chunks = pymupdf4llm.to_markdown(str(path), page_chunks=True, use_ocr=False, show_progress=False)
    return [chunk.get("text", "").strip() for chunk in chunks]


def _internal_ocr(
    path: Path,
    indexes: list[int],
    config: AppConfig,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> dict[int, str]:
    images: dict[int, Image.Image] = {}
    with fitz.open(path) as document:
        for index in indexes:  # renderiza em série (PyMuPDF não é thread-safe), OCR em paralelo
            check_cancel(cancel)
            page = document[index]
            zoom = min(config.pdf_render_dpi / 72, 5000 / max(page.rect.width, page.rect.height, 1))
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if image.getextrema() != ((255, 255),) * 3:
                images[index] = image
    texts: dict[int, str] = {}
    total = len(images)
    stop_ocr = threading.Event()
    pool = ThreadPoolExecutor(max_workers=_workers(config))
    try:
        futures = {}
        for index, image in images.items():
            check_cancel(cancel)
            futures[pool.submit(image_to_text, image, config, cancel=stop_ocr)] = index
        pending = set(futures)
        while pending:
            check_cancel(cancel)
            done, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
            for future in done:
                texts[futures[future]] = future.result().strip()
                report(progress, f"OCR: página {len(texts)} de {total}")
        check_cancel(cancel)
    finally:
        stop_ocr.set()
        pool.shutdown(wait=True, cancel_futures=True)
    return texts


def convert_pdf(
    path: Path,
    config: AppConfig,
    force_ocr: bool = False,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> ConversionResult:
    with fitz.open(path) as document:
        if document.needs_pass:
            raise RuntimeError("PDF protegido por senha.")
        page_count = document.page_count
        ocr_pages = _pages_needing_ocr(document, config, force_ocr)

    used_ocr = False
    method = "pdf-text"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        source = path
        if ocr_pages:
            ocred = Path(tmp) / "ocr.pdf"
            if _run_ocrmypdf(path, ocred, config, force_ocr, progress, cancel, len(ocr_pages)):
                source, used_ocr, method = ocred, True, "pdf-ocrmypdf"
        check_cancel(cancel)
        report(progress, f"Lendo {page_count} página(s)…")
        pages = _markdown_pages(source)
        if ocr_pages and not used_ocr:  # sem OCRmyPDF: OCR interno só nas páginas sem texto
            for index, text in _internal_ocr(path, ocr_pages, config, progress, cancel).items():
                if len(text) > len(pages[index]):
                    pages[index] = text
            used_ocr, method = True, "pdf-ocr"

    if not any(pages):
        raise RuntimeError("Nenhuma página retornou texto.")
    if config.clean_headers_footers:
        pages, removed = clean_page_furniture(pages)
        if removed:
            logger.info("Cabeçalho/rodapé removido de %s: %s", path.name, " | ".join(removed[:12]))
    parts = [f"# {path.stem}"]
    for number, text in enumerate(pages, 1):
        heading = page_heading(number, config.compact_page_marks)
        parts.append(f"{heading}\n\n" + (text or "[Sem texto extraído nesta página.]"))
    return ConversionResult(markdown="\n\n".join(parts), method=method, used_ocr=used_ocr, pages=len(pages))
