from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from threading import Event
from xml.etree import ElementTree
from zipfile import ZipFile

import mammoth
from markdownify import markdownify as html_to_markdown

from converters.common import ConversionResult, check_cancel
from converters.processes import run_process

logger = logging.getLogger("markdown_converter")
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_PAGE_FIELD = re.compile(r"^\s*(?:PAGE|NUMPAGES)\b", re.I)
_NOTE_REF = re.compile(
    r'<sup><a href="#((?:end|foot)note-\d+)" id="[^"]+">\[(\d+)\]</a></sup>'
)
_NOTE_ITEM = re.compile(r'<li id="((?:end|foot)note-\d+)">(.*?)</li>', re.S)


def _to_markdown(html: str) -> str:
    return html_to_markdown(html, heading_style="ATX", bullets="-", strip=["span"]).strip()


def _with_markdown_notes(html: str) -> str:
    refs = dict(_NOTE_REF.findall(html))
    labels = {key: number for key, number in refs.items() if re.search(rf'<li id="{key}">', html)}
    if len(set(labels.values())) < len(labels):
        labels = {key: f"{key.split('-')[0]}-{number}" for key, number in labels.items()}
    notes = []

    def collect(match: re.Match[str]) -> str:
        key, content = match.groups()
        if key not in labels:
            return match[0]
        content = re.sub(r'<a href="#(?:end|foot)note-ref-\d+">↑</a>', "", content)
        lines = _to_markdown(content).splitlines()
        if not lines:
            labels.pop(key)
            return match[0]
        notes.append(f"[^{labels[key]}]: {lines[0]}" + "".join(f"\n    {line}" for line in lines[1:]))
        return ""

    html = _NOTE_ITEM.sub(collect, html)
    html = re.sub(r"<ol>\s*</ol>", "", html)
    html = _NOTE_REF.sub(lambda match: f"[^{labels[match[1]]}]" if match[1] in labels else match[0], html)
    return "\n\n".join(part for part in (_to_markdown(html), *notes) if part)


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    fields: list[str] = []

    def read(element: ElementTree.Element):
        for child in element:
            if child.tag == _W + "p":
                continue  # o parágrafo da caixa de texto é lido separadamente
            if child.tag == _W + "fldSimple" and _PAGE_FIELD.match(child.get(_W + "instr", "")):
                continue
            if child.tag == _W + "fldChar":
                kind = child.get(_W + "fldCharType")
                if kind == "begin":
                    fields.append("")
                elif kind == "end" and fields:
                    fields.pop()
            elif child.tag == _W + "instrText" and fields:
                fields[-1] += child.text or ""
            elif child.tag == _W + "t" and not any(_PAGE_FIELD.match(field) for field in fields):
                yield child.text or ""
            elif child.tag in {_W + "tab", _W + "br"}:
                yield " "
            else:
                yield from read(child)

    return "".join(read(paragraph)).strip()


def _headers_footers(path: Path) -> tuple[list[str], list[str]]:
    values: dict[str, list[str]] = {"header": [], "footer": []}
    with ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            part = re.fullmatch(r"word/(header|footer)[^/]*\.xml", name)
            if not part:
                continue
            try:
                root = ElementTree.fromstring(archive.read(name))
            except ElementTree.ParseError:
                logger.warning("Parte inválida do Word: %s", name, exc_info=True)
                continue
            for paragraph in root.iter(_W + "p"):
                value = _paragraph_text(paragraph)
                if value and value not in values[part[1]]:
                    values[part[1]].append(value)
    return values["header"], values["footer"]


def convert_docx(path: Path, *, cancel: Event | None = None) -> ConversionResult:
    check_cancel(cancel)
    warnings = []
    method = "docx-mammoth"
    try:
        with path.open("rb") as file:
            result = mammoth.convert_to_html(file)
    except Exception:
        pandoc = shutil.which("pandoc")
        if not pandoc:
            raise
        logger.warning("Falha no Mammoth em %s; tentando Pandoc.", path.name, exc_info=True)
        args = [pandoc, "-f", "docx", "-t", "gfm", "--wrap=none", "--track-changes=accept", str(path)]
        with tempfile.TemporaryFile() as output:
            if run_process(args, stdout=output, timeout=120, cancel=cancel):
                raise
            output.seek(0)
            markdown = output.read().decode("utf-8").strip()
        method = "docx-pandoc"
        warnings.append("Mammoth falhou; usado o Pandoc")
    else:
        markdown = _with_markdown_notes(result.value)
        relevant = [m.message for m in result.messages if "style" not in m.message.lower()]
        if relevant and markdown:
            notes = "\n".join(f"- {message}" for message in relevant)
            markdown += f"\n\n<!-- Avisos da conversão DOCX:\n{notes}\n-->"

    check_cancel(cancel)
    headers, footers = _headers_footers(path)
    furniture = [f"**Cabeçalho da página (Word):** {text}" for text in headers]
    furniture += [f"**Rodapé da página (Word):** {text}" for text in footers]
    if furniture:
        markdown = "\n\n".join(part for part in (markdown, "---", *furniture) if part)
    if not markdown:
        warning = "O documento Word não tem texto (pode conter só imagens)."
        warnings.append(warning)
        markdown = f"<!-- Aviso: {warning[0].lower() + warning[1:]} -->"
    return ConversionResult(markdown=markdown, method=method, warnings=tuple(warnings))
