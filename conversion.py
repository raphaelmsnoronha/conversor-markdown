"""Núcleo da conversão: arquivo -> texto Markdown -> arquivo .md."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, replace
from pathlib import Path

from config import AppConfig, load_config
from converters.common import ConversionResult, ProgressFn, check_cancel
from file_detector import detect_file_type
from logger import setup_logger
from markdown_writer import write_unique_markdown
from postprocess import document_front_matter, estimate_tokens, front_matter, mask_data


@dataclass(frozen=True)
class Converted:
    source: Path
    markdown: str  # texto final, com cabeçalho YAML se estiver ligado
    body: str  # texto sem o cabeçalho YAML (para juntar vários em um só)
    method: str
    used_ocr: bool
    pages: int
    tokens: int
    masked: int  # quantos dados foram mascarados


def convert_text(
    input_path: str | Path,
    conversion_mode: str = "auto",
    *,
    config: AppConfig | None = None,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> Converted:
    """Converte um arquivo e devolve o Markdown, sem gravar nada."""
    config = config or load_config()
    logger = setup_logger()

    source = Path(input_path).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {source}")
    if not source.is_file():
        raise ValueError(f"O caminho não é um arquivo: {source}")

    file_type = _resolve_conversion_mode(source, conversion_mode)
    logger.info("Iniciando conversão: input=%s type=%s requested_mode=%s", source, file_type, conversion_mode)
    check_cancel(cancel)

    result: ConversionResult
    if file_type == "docx":
        from converters.docx_converter import convert_docx

        result = convert_docx(source)
    elif file_type == "pdf":
        from converters.pdf_converter import convert_pdf

        result = convert_pdf(source, config, force_ocr=conversion_mode == "pdf_ocr",
                             progress=progress, cancel=cancel)
    elif file_type == "image":
        from converters.image_converter import convert_image

        result = convert_image(source, config, cancel=cancel)
    elif file_type == "html":
        from converters.html_converter import convert_html

        result = convert_html(source)
    elif file_type == "excel":
        from converters.excel_converter import convert_excel

        result = convert_excel(source)
    elif file_type == "word_legacy":
        from converters.office_converter import convert_legacy_word

        result = convert_legacy_word(source, cancel=cancel)
    elif file_type == "markitdown":
        from converters.office_converter import convert_with_markitdown

        result = convert_with_markitdown(source)
    elif file_type == "email":
        from converters.office_converter import convert_eml

        result = convert_eml(source)
    else:
        raise ValueError(f"Formato não suportado: {source.suffix or source.name}")
    check_cancel(cancel)

    body = result.markdown.strip()
    masked = 0
    if config.mask_data:
        body, masked = mask_data(body, config.mask_names)
    markdown = body
    if config.front_matter:
        origin = mask_data(source.name, config.mask_names)[0] if config.mask_data else source.name
        header = document_front_matter(origin, result.method, result.used_ocr, result.pages,
                                       body, config.mask_data)
        markdown = f"{header}\n\n{body}"

    check_cancel(cancel)
    logger.info("Conversão concluída: input=%s method=%s used_ocr=%s mascarados=%s",
                source, result.method, result.used_ocr, masked)
    return Converted(source=source, markdown=markdown, body=body, method=result.method,
                     used_ocr=result.used_ocr, pages=result.pages,
                     tokens=estimate_tokens(markdown), masked=masked)


def save_markdown(
    source: Path,
    markdown: str,
    output_dir: str | None = None,
    overwrite: bool | None = None,
    config: AppConfig | None = None,
    taken: set[Path] | None = None,
    *,
    cancel: threading.Event | None = None,
) -> Path:
    """Grava o .md ao lado da origem ou na pasta de destino e devolve o caminho."""
    config = config or load_config()
    if output_dir is not None:
        config = replace(config, output_dir=output_dir)
    if overwrite is not None:
        config = replace(config, overwrite=overwrite)
    output_path = write_unique_markdown(source, markdown, config, taken, cancel=cancel)
    setup_logger().info("Markdown gravado: %s", output_path)
    return output_path


def convert_file(
    input_path: str | Path,
    conversion_mode: str = "auto",
    output_dir: str | None = None,
    *,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
    taken: set[Path] | None = None,
) -> Path:
    config = load_config()
    converted = convert_text(input_path, conversion_mode, config=config, progress=progress, cancel=cancel)
    output_path = save_markdown(
        converted.source, converted.markdown, output_dir, config=config, taken=taken, cancel=cancel,
    )
    if config.open_after_conversion:
        os.startfile(output_path)  # type: ignore[attr-defined]
    return output_path


def merge_documents(
    items: list[Converted], title: str, masked: bool, mask_names: dict[str, str] | None = None,
) -> str:
    """Junta vários documentos em um só Markdown, com índice, na ordem recebida."""
    lines = []
    sections = []
    if masked:
        title = mask_data(title, mask_names)[0]
    for number, item in enumerate(items, 1):
        name = mask_data(item.source.name, mask_names)[0] if masked else item.source.name
        label = f"Documento {number} — {name}"
        lines.append(f"{number}. {name}")
        body = item.body
        own_title = f"# {item.source.stem}"
        if masked:
            own_title = mask_data(own_title, mask_names)[0]
        if body.startswith(own_title + "\n") or body == own_title:
            body = body[len(own_title):].lstrip()
        sections.append(f"# {label}\n\n{body}")
    content = f"# {title}\n\n## Índice\n\n" + "\n".join(lines) + "\n\n---\n\n" + "\n\n---\n\n".join(sections)
    from datetime import datetime

    header = front_matter(
        {
            "reunido_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "documentos": len(items),
            "ocr": any(item.used_ocr for item in items),
            "tokens_aprox": estimate_tokens(content),
            "dados_mascarados": True if masked else None,
        }
    )
    return f"{header}\n\n{content}"


def _resolve_conversion_mode(source: Path, conversion_mode: str) -> str:
    detected = detect_file_type(source)
    if conversion_mode == "auto":
        return detected
    if conversion_mode == "docx":
        if detected not in {"docx", "word_legacy"}:
            raise ValueError("O modo Word aceita apenas .docx, .doc, .rtf ou .odt.")
        return detected
    if conversion_mode in {"pdf", "pdf_ocr"}:
        if source.suffix.lower() != ".pdf":
            raise ValueError("O modo PDF aceita apenas arquivos .pdf.")
        return "pdf"
    if conversion_mode == "image":
        if detected != "image":
            raise ValueError("O modo imagem aceita apenas .png, .jpg, .jpeg, .webp, .tif, .tiff, .bmp ou .gif.")
        return "image"
    if conversion_mode == "html":
        if detected != "html":
            raise ValueError("O modo HTML aceita apenas .html, .htm, .xhtml, .mhtml ou .mht.")
        return "html"
    if conversion_mode == "excel":
        if detected != "excel":
            raise ValueError("O modo Excel aceita apenas .xlsx, .xlsm, .xltx, .xltm, .xls, .csv ou .tsv.")
        return "excel"
    raise ValueError(f"Modo de conversão desconhecido: {conversion_mode}")
