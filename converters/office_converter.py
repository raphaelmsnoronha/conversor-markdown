"""Formatos extras: Word antigo (.doc/.rtf/.odt), PowerPoint, EPUB e e-mails."""
from __future__ import annotations

import email
import email.policy
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from markdownify import markdownify as html_to_markdown

from converters.common import ConversionResult

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _soffice() -> str:
    found = shutil.which("soffice")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        candidate = Path(base) / "LibreOffice" / "program" / "soffice.exe"
        if base and candidate.exists():
            return str(candidate)
    raise RuntimeError(
        "Para .doc, .rtf e .odt é preciso o LibreOffice (winget install TheDocumentFoundation.LibreOffice)."
    )


def convert_legacy_word(path: Path) -> ConversionResult:
    """Converte .doc/.rtf/.odt para .docx com o LibreOffice e reaproveita o conversor de Word."""
    from converters.docx_converter import convert_docx

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        # Perfil próprio e fixo: funciona com o LibreOffice aberto e não recria o perfil a cada uso.
        profile_dir = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "MarkdownConverter", "libreoffice")
        profile = profile_dir.as_uri()
        subprocess.run(
            [_soffice(), f"-env:UserInstallation={profile}", "--headless", "--convert-to", "docx",
             "--outdir", tmp, str(path)],
            check=True, capture_output=True, timeout=300, creationflags=_NO_WINDOW,
        )
        converted = Path(tmp, f"{path.stem}.docx")
        if not converted.exists():
            raise RuntimeError(f"O LibreOffice não conseguiu abrir {path.name}.")
        result = convert_docx(converted)
    return ConversionResult(markdown=result.markdown, method="libreoffice-docx")


def convert_with_markitdown(path: Path) -> ConversionResult:
    """PowerPoint, EPUB e Outlook .msg pelo MarkItDown (Microsoft)."""
    from markitdown import MarkItDown

    result = MarkItDown(enable_plugins=False).convert(str(path))
    return ConversionResult(markdown=result.text_content or "", method="markitdown")


def convert_eml(path: Path) -> ConversionResult:
    with path.open("rb") as file:
        msg = email.message_from_binary_file(file, policy=email.policy.default)

    lines = [f"# {msg.get('subject', '(sem assunto)')}", ""]
    for header, label in (("from", "De"), ("to", "Para"), ("cc", "Cc"), ("date", "Data")):
        if msg.get(header):
            lines.append(f"- **{label}:** {msg[header]}")
    lines.append("")

    body = msg.get_body(preferencelist=("plain", "html"))
    if body is not None:
        content = body.get_content()
        if body.get_content_type() == "text/html":
            content = html_to_markdown(content, heading_style="ATX", bullets="-", strip=["span"])
        lines.append(content.strip())

    attachments = [part.get_filename() for part in msg.iter_attachments() if part.get_filename()]
    if attachments:
        lines += ["", "## Anexos", *[f"- {name}" for name in attachments]]
    return ConversionResult(markdown="\n".join(lines), method="email")
