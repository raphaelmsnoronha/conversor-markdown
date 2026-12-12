from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

APP_NAME = "MD Noronha"
APP_ID = "Noronha.MDNoronha"


@dataclass(frozen=True)
class AppConfig:
    hotkey: str = "ctrl+alt+m"
    output_mode: str = "same_folder"
    output_dir: str = ""
    overwrite: bool = False
    open_after_conversion: bool = False
    ocr_language: str = "por+eng"
    tesseract_cmd: str = ""
    tessdata_dir: str = ""
    min_pdf_text_chars: int = 40
    pdf_render_dpi: int = 300
    deskew: bool = True
    use_ocrmypdf: bool = True
    ocr_workers: int = 0  # 0 = automático (núcleos - 1)
    ocr_timeout_min: int = 180  # limite do OCRmyPDF por arquivo; 0 = sem limite
    # Limpeza para IA
    front_matter: bool = True  # cabeçalho YAML com origem, data, método e OCR
    compact_page_marks: bool = True  # "[p. 3]" no lugar de "## Página 3"
    clean_headers_footers: bool = True  # tira cabeçalho/rodapé repetido de PDF
    mask_data: bool = False  # mascara CPF, CNPJ, e-mail e telefone (opcional)
    mask_names: dict[str, str] = field(default_factory=dict)  # "Nome real": "AUTOR"
    # Janela
    theme: str = "auto"  # auto | claro | escuro
    window_geometry: str = ""


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_path(*parts: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base.joinpath(*parts)


def config_path() -> Path:
    return app_dir() / "config.json"


def _read_raw(path: Path) -> dict[str, Any]:
    """Lê o config.json; arquivo ausente, vazio ou com erro de digitação vira {}."""
    try:
        with path.open("r", encoding="utf-8-sig") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_config() -> AppConfig:
    path = config_path()
    if not path.exists():
        save_default_config(path)
        return AppConfig()

    defaults = asdict(AppConfig())
    for key, value in _read_raw(path).items():
        # Ignora chave desconhecida e valor de tipo errado (ex.: texto onde vai número).
        if key in defaults and isinstance(value, type(defaults[key])):
            defaults[key] = value
    return AppConfig(**defaults)


def config_error() -> str:
    """Mensagem se o config.json existe mas não pôde ser lido; vazio se está tudo certo."""
    path = config_path()
    if not path.exists():
        return ""
    try:
        with path.open("r", encoding="utf-8-sig") as file:
            json.load(file)
    except (OSError, ValueError) as exc:
        return f"O config.json tem um erro e foi ignorado (usando o padrão): {exc}"
    return ""


def save_default_config(path: Path) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as file:
            json.dump(asdict(AppConfig()), file, ensure_ascii=False, indent=2)
            file.write("\n")
    except OSError:
        pass


def save_setting(key: str, value: Any) -> None:
    """Grava uma opção no config.json sem mexer nas outras."""
    if config_error():
        return  # não sobrescreve um arquivo que o usuário precisa corrigir
    path = config_path()
    data = _read_raw(path)
    data[key] = value
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
    except OSError:
        pass


def save_output_dir(output_dir: str) -> None:
    save_setting("output_dir", output_dir)
