from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from config import load_config
from explorer_selection import get_selected_file
from file_detector import detect_file_type
from hotkey import register_hotkey, run_hotkey_listener, unhook_hotkeys, wait_for_hotkeys
from logger import setup_logger
from markdown_writer import build_output_path, write_markdown
from notifications import notify_error, notify_success


def convert_file(
    input_path: str | Path,
    conversion_mode: str = "auto",
    output_dir: str | None = None,
) -> Path:
    config = load_config()
    logger = setup_logger()

    source = Path(input_path).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {source}")
    if not source.is_file():
        raise ValueError(f"O caminho não é um arquivo: {source}")

    file_type = _resolve_conversion_mode(source, conversion_mode)
    logger.info(
        "Iniciando conversão: input=%s type=%s requested_mode=%s",
        source,
        file_type,
        conversion_mode,
    )

    if file_type == "docx":
        from converters.docx_converter import convert_docx

        result = convert_docx(source)
    elif file_type == "pdf":
        from converters.pdf_converter import convert_pdf

        result = convert_pdf(source, config, force_ocr=conversion_mode == "pdf_ocr")
    elif file_type == "image":
        from converters.image_converter import convert_image

        result = convert_image(source, config)
    elif file_type == "html":
        from converters.html_converter import convert_html

        result = convert_html(source)
    elif file_type == "excel":
        from converters.excel_converter import convert_excel

        result = convert_excel(source)
    elif file_type == "word_legacy":
        from converters.office_converter import convert_legacy_word

        result = convert_legacy_word(source)
    elif file_type == "markitdown":
        from converters.office_converter import convert_with_markitdown

        result = convert_with_markitdown(source)
    elif file_type == "email":
        from converters.office_converter import convert_eml

        result = convert_eml(source)
    else:
        raise ValueError(f"Formato não suportado: {source.suffix}")

    if output_dir is not None:
        config = replace(config, output_dir=output_dir)
    output_path = build_output_path(source, config)
    write_markdown(output_path, result.markdown)

    logger.info(
        "Conversão concluída: input=%s output=%s method=%s used_ocr=%s",
        source,
        output_path,
        result.method,
        result.used_ocr,
    )

    if config.open_after_conversion:
        os.startfile(output_path)  # type: ignore[attr-defined]

    return output_path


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


def convert_selected_file() -> None:
    logger = setup_logger()
    try:
        selected = get_selected_file()
        if not selected:
            raise RuntimeError("Nenhum arquivo selecionado no Windows Explorer.")
        output_path = convert_file(selected)
        notify_success("Markdown gerado", str(output_path))
    except Exception as exc:
        logger.exception("Falha na conversão por atalho")
        notify_error("Falha ao converter", str(exc))


def run_background() -> None:
    config = load_config()
    logger = setup_logger()
    logger.info("Aplicativo iniciado em segundo plano. Hotkey=%s", config.hotkey)
    notify_success("Conversor Markdown", f"Rodando em segundo plano: {config.hotkey}")
    register_hotkey(config.hotkey, convert_selected_file)

    try:
        from tray import run_tray

        run_tray(convert_selected_file, unhook_hotkeys)
    except Exception as exc:
        logger.warning("Bandeja indisponível; mantendo apenas hotkey. error=%s", exc)
        wait_for_hotkeys()


def install_requirements() -> int:
    requirements = Path(__file__).with_name("requirements.txt")
    return subprocess.call([sys.executable, "-m", "pip", "install", "-r", str(requirements)])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Converte DOCX, PDF e imagens em Markdown no Windows."
    )
    parser.add_argument("file", nargs="?", help="Arquivo para converter manualmente.")
    parser.add_argument(
        "--mode",
        choices=["auto", "docx", "pdf", "pdf_ocr", "image", "html", "excel"],
        default="auto",
        help="Tipo de conversão a usar.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a janela para escolher arquivo e conversão.",
    )
    parser.add_argument(
        "--background",
        action="store_true",
        help="Executa em segundo plano aguardando o atalho global.",
    )
    parser.add_argument(
        "--install-deps",
        action="store_true",
        help="Instala as dependências listadas em requirements.txt.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.install_deps:
        return install_requirements()

    logger = setup_logger()
    try:
        if args.background:
            run_background()
            return 0
        if args.gui or not args.file:
            from gui import run_gui

            run_gui(convert_file)
            return 0
        if args.file:
            output_path = convert_file(args.file, args.mode)
            print(f"Arquivo Markdown gerado: {output_path}")
            return 0
    except KeyboardInterrupt:
        logger.info("Aplicativo encerrado pelo usuário.")
        return 0
    except Exception as exc:
        logger.exception("Falha na execução")
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
