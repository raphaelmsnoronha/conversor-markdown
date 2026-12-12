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
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import fitz
from PIL import Image

from config import AppConfig
from converters.common import ConversionCancelled, ConversionResult, ProgressFn, check_cancel, report
from converters.ocr import image_to_text, tessdata_env
from postprocess import clean_page_furniture, page_heading

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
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


def _kill_tree(proc: subprocess.Popen) -> None:
    """Encerra o OCRmyPDF e os processos filhos (um por núcleo)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, creationflags=NO_WINDOW, timeout=15)
        else:
            proc.kill()
    except Exception:
        proc.kill()
    try:
        proc.wait(timeout=10)
    except Exception:
        pass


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
    limit = config.ocr_timeout_min * 60
    started = time.monotonic()
    errors_path = target.with_suffix(".stderr.txt")
    with errors_path.open("w", encoding="utf-8", errors="replace") as errors:
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=errors,
                                creationflags=NO_WINDOW)
        while proc.poll() is None:
            elapsed = time.monotonic() - started
            if cancel is not None and cancel.is_set():
                _kill_tree(proc)
                raise ConversionCancelled("Conversão cancelada.")
            if limit and elapsed > limit:
                _kill_tree(proc)
                raise RuntimeError(
                    f"O OCR passou do limite de {config.ocr_timeout_min} minutos e foi interrompido. "
                    "Aumente 'ocr_timeout_min' no config.json ou divida o PDF."
                )
            pages = f" de {page_count} página(s)" if page_count else ""
            report(progress, f"OCR{pages}… {int(elapsed // 60):02d}:{int(elapsed % 60):02d}")
            time.sleep(0.25)
    if proc.returncode == 0 and target.exists():
        return True
    try:
        detail = errors_path.read_text(encoding="utf-8", errors="replace").strip()[-1500:]
    except OSError:
        detail = ""
    logger.warning("OCRmyPDF falhou (código %s) em %s; usando o OCR interno. Saída: %s",
                   proc.returncode, source, detail)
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
    pool = ThreadPoolExecutor(max_workers=_workers(config))
    try:
        futures = {pool.submit(image_to_text, image, config): index for index, image in images.items()}
        for done, future in enumerate(as_completed(futures), 1):
            check_cancel(cancel)
            texts[futures[future]] = future.result().strip()
            report(progress, f"OCR: página {done} de {total}")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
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
