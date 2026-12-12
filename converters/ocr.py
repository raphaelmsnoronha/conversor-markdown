"""OCR de imagem com Tesseract.

v2 (12/12/2026): usa a tessdata_best (variável TESSDATA_PREFIX) antes da cópia "fast" embutida,
endireita a página antes do OCR e, se o modo automático ler pouco, tenta o modo de bloco único.
"""
from __future__ import annotations

from pathlib import Path
import os
import shutil

from PIL import Image, ImageOps
import pytesseract

from config import AppConfig, app_dir


def configure_tesseract(config: AppConfig) -> None:
    command = _find_tesseract(config)
    if command:
        pytesseract.pytesseract.tesseract_cmd = str(command)


def tessdata_env(config: AppConfig) -> dict[str, str]:
    tessdata_dir = _resolve_tessdata_dir(config)
    return {"TESSDATA_PREFIX": str(tessdata_dir)} if tessdata_dir else {}


def image_to_text(image: Image.Image | Path, config: AppConfig) -> str:
    configure_tesseract(config)
    os.environ.update(tessdata_env(config))
    if isinstance(image, Path):
        image = Image.open(image)
    if config.deskew:
        image = deskew(image)
    try:
        text = _ocr(image, config, psm=3)
        if len(text.split()) < 200:  # página curta ou mal segmentada: confere com bloco único
            alt = _ocr(image, config, psm=6)
            if len(alt.split()) > len(text.split()) * 1.3:
                text = alt
        return text
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract não encontrado. Instale o Tesseract OCR no Windows ou configure "
            "'tesseract_cmd' no config.json."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise RuntimeError(f"Falha no OCR com Tesseract: {exc}") from exc


def _ocr(image: Image.Image, config: AppConfig, psm: int) -> str:
    return pytesseract.image_to_string(image, lang=config.ocr_language, config=f"--oem 1 --psm {psm}")


def deskew(image: Image.Image, limit: float = 6.0, step: float = 0.25) -> Image.Image:
    """Endireita página inclinada (até ±6°) pelo perfil de linhas de texto."""
    try:
        import numpy as np
    except ImportError:
        return image
    gray = ImageOps.grayscale(image)
    scale = 1000 / max(gray.size)
    small = gray.resize((max(1, int(gray.width * scale)), max(1, int(gray.height * scale))))
    ink = small.point(lambda v: 255 if v < 140 else 0)
    best_angle, best_score = 0.0, -1.0
    angle = -limit
    while angle <= limit + 1e-9:
        rows = np.asarray(ink.rotate(angle, fillcolor=0), dtype=np.float32).sum(axis=1)
        score = float(np.var(rows))
        if score > best_score:
            best_angle, best_score = angle, score
        angle += step
    if abs(best_angle) < 0.3:
        return image
    fill = "white" if image.mode in ("RGB", "L") else None
    return image.rotate(best_angle, expand=True, fillcolor=fill, resample=Image.BICUBIC)


def _find_tesseract(config: AppConfig) -> Path | None:
    candidates: list[Path] = []
    if config.tesseract_cmd:
        candidates.append(_resolve_app_relative_path(config.tesseract_cmd))

    path_command = shutil.which("tesseract")
    if path_command:
        candidates.append(Path(path_command))

    candidates.extend(
        [
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files\PDF24\tesseract\tesseract.exe"),
        ]
    )

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _resolve_tessdata_dir(config: AppConfig) -> Path | None:
    candidates: list[Path] = []
    if config.tessdata_dir:
        candidates.append(_resolve_app_relative_path(config.tessdata_dir))
    if os.environ.get("TESSDATA_PREFIX"):  # tessdata_best instalada no sistema
        candidates.append(Path(os.environ["TESSDATA_PREFIX"]))
    candidates.append(app_dir() / "resources" / "tessdata")

    for candidate in candidates:
        if (candidate / "por.traineddata").exists():
            return candidate
    return None


def _resolve_app_relative_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return app_dir() / path
