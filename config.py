from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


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


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_path(*parts: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    return base.joinpath(*parts)


def config_path() -> Path:
    return app_dir() / "config.json"


def load_config() -> AppConfig:
    path = config_path()
    if not path.exists():
        save_default_config(path)
        return AppConfig()

    with path.open("r", encoding="utf-8") as file:
        data: dict[str, Any] = json.load(file)

    defaults = AppConfig()
    values = {field: getattr(defaults, field) for field in defaults.__dataclass_fields__}
    values.update({key: value for key, value in data.items() if key in values})
    return AppConfig(**values)


def save_default_config(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = AppConfig().__dict__
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def save_output_dir(output_dir: str) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    data["output_dir"] = output_dir
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
