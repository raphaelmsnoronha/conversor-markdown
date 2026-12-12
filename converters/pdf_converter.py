"""PDF -> Markdown.

v2 (12/12/2026):
- PDF digital: pymupdf4llm (mantém títulos, listas e TABELAS em Markdown).
- Páginas escaneadas: OCRmyPDF (endireita, gira, tessdata_best, todas as CPUs) quando instalado;
  senão, OCR interno com deskew e páginas em paralelo.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz
from PIL import Image

from config import AppConfig
from converters.common import ConversionResult
from converters.ocr import image_to_text, tessdata_env

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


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


def _run_ocrmypdf(source: Path, target: Path, config: AppConfig, force_ocr: bool) -> bool:
    exe = shutil.which("ocrmypdf")
    if not exe or not config.use_ocrmypdf:
        return False
    cmd = [exe, "-l", config.ocr_language, "--rotate-pages", "--deskew",
           "--output-type", "pdf", "--optimize", "0", "--jobs", str(_workers(config) + 1),
           "--force-ocr" if force_ocr else "--skip-text",
           "-q", str(source), str(target)]
    env = {**os.environ, **tessdata_env(config)}
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, creationflags=NO_WINDOW)
    return proc.returncode == 0 and target.exists()


def _markdown_pages(path: Path) -> list[str]:
    import pymupdf4llm

    chunks = pymupdf4llm.to_markdown(str(path), page_chunks=True, use_ocr=False, show_progress=False)
    return [chunk.get("text", "").strip() for chunk in chunks]


def _internal_ocr(path: Path, indexes: list[int], config: AppConfig) -> dict[int, str]:
    images: dict[int, Image.Image] = {}
    with fitz.open(path) as document:
        for index in indexes:  # renderiza em série (PyMuPDF não é thread-safe), OCR em paralelo
            page = document[index]
            zoom = min(config.pdf_render_dpi / 72, 5000 / max(page.rect.width, page.rect.height, 1))
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csRGB, alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if image.getextrema() != ((255, 255),) * 3:
                images[index] = image
    with ThreadPoolExecutor(max_workers=_workers(config)) as pool:
        texts = pool.map(lambda item: (item[0], image_to_text(item[1], config).strip()), images.items())
        return dict(texts)


def convert_pdf(path: Path, config: AppConfig, force_ocr: bool = False) -> ConversionResult:
    with fitz.open(path) as document:
        if document.needs_pass:
            raise RuntimeError("PDF protegido por senha.")
        ocr_pages = _pages_needing_ocr(document, config, force_ocr)

    used_ocr = False
    method = "pdf-text"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        source = path
        if ocr_pages:
            ocred = Path(tmp) / "ocr.pdf"
            if _run_ocrmypdf(path, ocred, config, force_ocr):
                source, used_ocr, method = ocred, True, "pdf-ocrmypdf"
        pages = _markdown_pages(source)
        if ocr_pages and not used_ocr:  # sem OCRmyPDF: OCR interno só nas páginas sem texto
            for index, text in _internal_ocr(path, ocr_pages, config).items():
                if len(text) > len(pages[index]):
                    pages[index] = text
            used_ocr, method = True, "pdf-ocr"

    if not any(pages):
        raise RuntimeError("Nenhuma página retornou texto.")
    parts = [f"# {path.stem}"]
    for number, text in enumerate(pages, 1):
        parts.append(f"## Página {number}\n\n" + (text or "[Sem texto extraído nesta página.]"))
    return ConversionResult(markdown="\n\n".join(parts), method=method, used_ocr=used_ocr)
