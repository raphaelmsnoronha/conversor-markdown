"""Formatos extras: Word antigo (.doc/.rtf/.odt), PowerPoint, EPUB e e-mails."""
from __future__ import annotations

import email
import email.policy
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from threading import Event

from markdownify import markdownify as html_to_markdown

from converters.common import ConversionResult, check_cancel
from converters.processes import run_process


def _soffice() -> str:
    if os.name == "nt":
        console = shutil.which("soffice.com")
        if console:
            return console
    found = shutil.which("soffice")
    if found:
        if os.name == "nt" and (console := Path(found).with_name("soffice.com")).is_file():
            return str(console)
        return found
    mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if mac.is_file():
        return str(mac)
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        if base:
            directory = Path(base) / "LibreOffice" / "program"
            for name in ("soffice.com", "soffice.exe"):
                candidate = directory / name
                if candidate.is_file():
                    return str(candidate)
    raise RuntimeError(
        "Para .doc, .rtf e .odt é preciso o LibreOffice (winget install TheDocumentFoundation.LibreOffice)."
    )


def convert_legacy_word(path: Path, *, cancel: Event | None = None) -> ConversionResult:
    """Converte .doc/.rtf/.odt para .docx com o LibreOffice e reaproveita o conversor de Word."""
    from converters.docx_converter import convert_docx

    check_cancel(cancel)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, tempfile.TemporaryFile() as output:
        profile = (Path(tmp) / "perfil").as_uri()
        command = [_soffice(), f"-env:UserInstallation={profile}", "--headless", "--convert-to", "docx",
                   "--outdir", tmp, str(path)]
        try:
            code = run_process(command, stdout=output, stderr=subprocess.STDOUT, timeout=300, cancel=cancel)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("O LibreOffice passou do limite de 5 minutos e foi interrompido.") from exc
        converted = Path(tmp, f"{path.stem}.docx")
        if code or not converted.is_file():
            output.seek(0)
            detail = output.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"O LibreOffice não conseguiu abrir {path.name}. {detail}".rstrip())
        check_cancel(cancel)
        result = convert_docx(converted, cancel=cancel)
    return ConversionResult(markdown=result.markdown, method="libreoffice-docx", warnings=result.warnings)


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
