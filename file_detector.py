from __future__ import annotations

from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
HTML_EXTENSIONS = {".html", ".htm", ".xhtml", ".mhtml", ".mht"}
EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xltx", ".xltm", ".xls", ".csv", ".tsv"}
LEGACY_WORD_EXTENSIONS = {".doc", ".rtf", ".odt"}
MARKITDOWN_EXTENSIONS = {".pptx", ".epub", ".msg"}
EMAIL_EXTENSIONS = {".eml"}
TEXT_EXTENSIONS = {".txt", ".md"}
LATEX_EXTENSIONS = {".tex"}
SUPPORTED_EXTENSIONS = {
    ".docx", ".pdf", *IMAGE_EXTENSIONS, *HTML_EXTENSIONS, *EXCEL_EXTENSIONS,
    *LEGACY_WORD_EXTENSIONS, *MARKITDOWN_EXTENSIONS, *EMAIL_EXTENSIONS,
    *TEXT_EXTENSIONS, *LATEX_EXTENSIONS,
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
    if suffix == ".txt":
        return "text"
    if suffix == ".md":
        return "markdown"
    if suffix in LATEX_EXTENSIONS:
        return "latex"
    return "unsupported"


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS and not path.name.startswith("~$")


def _pattern(extensions: set[str]) -> str:
    return " ".join(f"*{ext}" for ext in sorted(extensions))


# Filtros para as janelas "Abrir arquivo" (um lugar só, para não ficarem desatualizados).
DIALOG_FILETYPES = [
    ("Arquivos suportados", _pattern(SUPPORTED_EXTENSIONS)),
    ("PDF", "*.pdf"),
    ("Word", _pattern({".docx", *LEGACY_WORD_EXTENSIONS})),
    ("Excel e planilhas", _pattern(EXCEL_EXTENSIONS)),
    ("Imagens", _pattern(IMAGE_EXTENSIONS)),
    ("E-mails", _pattern({".eml", ".msg"})),
    ("HTML e páginas salvas", _pattern(HTML_EXTENSIONS)),
    ("Texto e Markdown", _pattern(TEXT_EXTENSIONS)),
    ("LaTeX", _pattern(LATEX_EXTENSIONS)),
    ("Todos os arquivos", "*.*"),
]

TYPE_LABELS = {
    "docx": "Word",
    "word_legacy": "Word",
    "pdf": "PDF",
    "image": "Imagem",
    "html": "HTML",
    "excel": "Planilha",
    "markitdown": "Office",
    "email": "E-mail",
    "text": "Texto",
    "markdown": "Markdown",
    "latex": "LaTeX",
    "unsupported": "?",
}
