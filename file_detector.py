from __future__ import annotations

from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
HTML_EXTENSIONS = {".html", ".htm", ".xhtml", ".mhtml", ".mht"}
EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xltx", ".xltm", ".xls", ".csv", ".tsv"}
LEGACY_WORD_EXTENSIONS = {".doc", ".rtf", ".odt"}
MARKITDOWN_EXTENSIONS = {".pptx", ".epub", ".msg"}
EMAIL_EXTENSIONS = {".eml"}
SUPPORTED_EXTENSIONS = {
    ".docx", ".pdf", *IMAGE_EXTENSIONS, *HTML_EXTENSIONS, *EXCEL_EXTENSIONS,
    *LEGACY_WORD_EXTENSIONS, *MARKITDOWN_EXTENSIONS, *EMAIL_EXTENSIONS,
}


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
    if suffix in LEGACY_WORD_EXTENSIONS:
        return "word_legacy"
    if suffix in MARKITDOWN_EXTENSIONS:
        return "markitdown"
    if suffix in EMAIL_EXTENSIONS:
        return "email"
    return "unsupported"
