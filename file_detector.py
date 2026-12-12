from __future__ import annotations

from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
HTML_EXTENSIONS = {".html", ".htm", ".xhtml", ".mhtml", ".mht"}
EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xltx", ".xltm", ".xls", ".csv", ".tsv"}
SUPPORTED_EXTENSIONS = {".docx", ".pdf", *IMAGE_EXTENSIONS, *HTML_EXTENSIONS, *EXCEL_EXTENSIONS}


def detect_file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return "docx"
    if suffix == ".pdf":
        return "pdf"
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in HTML_EXTENSIONS:
        return "html"
    if suffix in EXCEL_EXTENSIONS:
        return "excel"
    return "unsupported"
