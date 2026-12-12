"""OCR de imagem com Tesseract.

v2 (12/12/2026): usa a tessdata_best (variável TESSDATA_PREFIX) antes da cópia "fast" embutida,
endireita a página antes do OCR e, se o modo automático ler pouco, tenta o modo de bloco único.
"""
from __future__ import annotations

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
from threading import Event

from PIL import Image, ImageOps

from config import AppConfig, app_dir, resource_path
from converters.common import check_cancel
from converters.processes import run_process

_OCR_TIMEOUT_SECONDS = 120


def tessdata_env(config: AppConfig) -> dict[str, str]:
    tessdata_dir = _resolve_tessdata_dir(config)
    return {"TESSDATA_PREFIX": str(tessdata_dir)} if tessdata_dir else {}


def image_to_text(image: Image.Image | Path, config: AppConfig, *, cancel: Event | None = None) -> str:
    check_cancel(cancel)
    if isinstance(image, Path):
        with Image.open(image) as opened:
            return image_to_text(opened, config, cancel=cancel)
    if config.deskew:
        image = deskew(image)
    command = str(_find_tesseract(config) or "tesseract")
    env = {**os.environ, **tessdata_env(config)}
    check_cancel(cancel)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "imagem.png"
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), rgba).convert("RGB")
        elif image.mode not in ("1", "L", "RGB"):
            image = image.convert("RGB")
        image.save(source, dpi=image.info.get("dpi") or ())
        text = _ocr(command, source, config.ocr_language, 3, env, cancel)
        if len(text.split()) < 200:  # página curta ou mal segmentada: confere com bloco único
            alt = _ocr(command, source, config.ocr_language, 6, env, cancel)
            if len(alt.split()) > len(text.split()) * 1.3:
                text = alt
        return text


def _ocr(
    command: str, source: Path, language: str, psm: int, env: dict[str, str], cancel: Event | None,
) -> str:
    args = [command, str(source), "stdout", "-l", language, "--oem", "1", "--psm", str(psm)]
    try:
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
            code = run_process(args, env=env, stdout=output, stderr=errors,
                               timeout=_OCR_TIMEOUT_SECONDS, cancel=cancel)
            if code:
                errors.seek(0)
                detail = errors.read().decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"Falha no OCR com Tesseract (código {code}): {detail}")
            output.seek(0)
            return output.read().decode("utf-8", errors="replace")
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Tesseract não encontrado. Instale o Tesseract OCR no Windows ou configure "
            "'tesseract_cmd' no config.json."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"O Tesseract passou do limite de {_OCR_TIMEOUT_SECONDS} segundos por tentativa.") from exc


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
    candidates.extend((resource_path("resources", "tessdata"), app_dir() / "resources" / "tessdata"))

    languages = [language for language in config.ocr_language.split("+") if not language.startswith("~")]
    for candidate in candidates:
        if candidate.is_dir() and all((candidate / f"{language}.traineddata").is_file() for language in languages):
            return candidate
    return None


def _resolve_app_relative_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return app_dir() / path
