"""OCR de imagem com Tesseract."""
from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from threading import Event

from PIL import Image, ImageFilter, ImageOps

from config import AppConfig, app_dir, resource_path
from converters.common import check_cancel
from converters.ocr_fix import fix_legal_ocr, legal_fix_warning
from converters.processes import run_process

_OCR_TIMEOUT_SECONDS = 120
logger = logging.getLogger("markdown_converter")


class _OcrTimeoutError(RuntimeError):
    """Erro interno para sinalizar estouro de tempo do Tesseract mantendo RuntimeError."""


def _is_timeout_error(exc: RuntimeError) -> bool:
    return (
        isinstance(exc, _OcrTimeoutError)
        or isinstance(exc.__cause__, subprocess.TimeoutExpired)
        or "passou do limite de" in str(exc)
    )


def _scale_image(image: Image.Image, factor: float) -> Image.Image:
    width = max(1, round(image.width * factor))
    height = max(1, round(image.height * factor))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def tessdata_env(config: AppConfig, *, need_configs: bool = False) -> dict[str, str]:
    tessdata_dir = _resolve_tessdata_dir(config)
    if need_configs and tessdata_dir and not (tessdata_dir / "configs" / "hocr").is_file():
        try:
            tessdata_dir = _tessdata_with_configs(tessdata_dir, _find_tesseract(config))
        except OSError:
            logger.warning("Não foi possível preparar a pasta de dados do OCRmyPDF.", exc_info=True)
            return {}
        if tessdata_dir is None:
            logger.warning("Configurações do Tesseract para OCRmyPDF indisponíveis (configs/hocr).")
    return {"TESSDATA_PREFIX": str(tessdata_dir)} if tessdata_dir else {}


def image_to_text(image: Image.Image | Path, config: AppConfig, *, cancel: Event | None = None) -> str:
    return recognize_image(image, config, cancel=cancel)[0]


def recognize_image(
    image: Image.Image | Path, config: AppConfig, *, cancel: Event | None = None,
) -> tuple[str, int]:
    check_cancel(cancel)
    if isinstance(image, Path):
        with Image.open(image) as opened:
            return recognize_image(opened, config, cancel=cancel)
    command = str(_find_tesseract(config) or "tesseract")
    env = {**os.environ, **tessdata_env(config)}
    dpi = image.info.get("dpi") or ()
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), rgba).convert("RGB")
    elif image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    rotation = _detect_rotation(image, command, env, config, cancel) if config.ocr_osd else 0
    if rotation:
        image = image.rotate(-rotation, expand=True, fillcolor="white")
    if config.deskew:
        image = deskew(image, cancel=cancel)
    if config.ocr_preprocess:
        image = _normalize_background(image)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "imagem.png"

        def recognize(candidate: Image.Image) -> str:
            check_cancel(cancel)
            candidate.save(source, dpi=dpi)
            text = _ocr(command, source, config.ocr_language, 3, env, cancel)
            words = len(text.split())
            if words < 200:
                try:
                    alt = _ocr(command, source, config.ocr_language, 6, env, cancel)
                except RuntimeError as exc:
                    if not _is_timeout_error(exc):
                        raise
                    logger.warning(
                        "Tesseract estourou o tempo na tentativa alternativa (PSM 6); "
                        "mantendo o resultado já obtido."
                    )
                else:
                    if len(alt.split()) > words * 1.3:
                        text = alt
            return text

        working_image = image
        try:
            text = recognize(working_image)
        except RuntimeError as exc:
            if not _is_timeout_error(exc):
                raise
            logger.warning(
                "Tesseract estourou o tempo na primeira passada; "
                "tentando novamente com a imagem reduzida a 60%."
            )
            working_image = _scale_image(image, 0.6)
            text = recognize(working_image)

        if config.ocr_osd and not rotation and (_text_quality(text) < 0.5 or len(text.split()) < 15):
            gray = ImageOps.grayscale(working_image)
            if sum(gray.histogram()[:200]):
                try:
                    alt = recognize(working_image.transpose(Image.Transpose.ROTATE_180))
                except RuntimeError as exc:
                    if not _is_timeout_error(exc):
                        raise
                    logger.warning(
                        "Tesseract estourou o tempo na tentativa com rotação de 180°; "
                        "mantendo o resultado já obtido."
                    )
                else:
                    if _text_quality(alt) * len(alt.split()) > _text_quality(text) * len(text.split()):
                        text = alt
    if not config.ocr_legal_fix:
        return text, 0
    text, changes = fix_legal_ocr(text)
    if changes:
        logger.info(legal_fix_warning(changes))
    return text, changes


def _detect_rotation(image, command, env, config, cancel) -> int:
    tessdata = env.get("TESSDATA_PREFIX")
    if tessdata and not (Path(tessdata) / "osd.traineddata").is_file():
        logger.info("OSD indisponível: osd.traineddata ausente.")
        return 0
    try:
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile() as output:
            small = image.copy()
            small.thumbnail((2000, 2000))
            source = Path(directory) / "osd.png"
            small.save(source, dpi=(300, 300))
            code = run_process([command, str(source), "stdout", "--psm", "0", "-l", "osd"],
                               timeout=30, env=env, stdout=output, cancel=cancel)
            if code:
                logger.info("Tesseract não detectou a orientação (código %s).", code)
                return 0
            output.seek(0)
            details = output.read().decode("utf-8", errors="replace")
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        logger.info("Não foi possível detectar a orientação da página.", exc_info=True)
        return 0
    rotation = re.search(r"^Rotate:\s*(90|180|270)\s*$", details, re.M)
    confidence = re.search(r"^Orientation confidence:\s*(\d+(?:\.\d+)?)\s*$", details, re.M)
    if rotation and confidence and float(confidence[1]) >= config.ocr_osd_min_conf:
        return int(rotation[1])
    return 0


def _text_quality(text: str) -> float:
    tokens = text.split()
    if not tokens:
        return 0.0
    normalized = unicodedata.normalize("NFD", text.casefold())
    plain = "".join(char for char in normalized if not unicodedata.combining(char))
    words = re.findall(r"\b[^\W\d_]{2,20}\b", plain)
    return min(1.0, sum(any(char in "aeiou" for char in word) for word in words) / len(tokens))


def _normalize_background(image: Image.Image) -> Image.Image:
    try:
        import numpy as np
    except ImportError:
        return image
    gray = ImageOps.grayscale(image)
    small = gray.resize((max(1, gray.width // 8), max(1, gray.height // 8)))
    bg = small.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(6))
    p5, p95 = np.percentile(np.asarray(bg), (5, 95))
    if p5 >= 200 and p95 - p5 <= 40:
        return image
    bg_full = bg.resize(gray.size, Image.Resampling.BILINEAR)
    normalized = np.asarray(gray, np.float32) / np.maximum(np.asarray(bg_full, np.float32), 1) * 255
    return Image.fromarray(np.clip(normalized, 0, 255).astype(np.uint8))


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
        raise _OcrTimeoutError(
            f"O Tesseract passou do limite de {_OCR_TIMEOUT_SECONDS} segundos por tentativa."
        ) from exc


def deskew(image: Image.Image, limit: float = 6.0, step: float = 0.25, *, cancel: Event | None = None) -> Image.Image:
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
        check_cancel(cancel)
        rows = np.asarray(ink.rotate(angle, fillcolor=0), dtype=np.float32).sum(axis=1)
        score = float(np.var(rows))
        if score > best_score:
            best_angle, best_score = angle, score
        angle += step
    if abs(best_angle) < 0.3:
        return image
    fill = "white" if image.mode in ("RGB", "L") else None
    return image.rotate(best_angle, expand=True, fillcolor=fill, resample=Image.BICUBIC)


def _tessdata_with_configs(tessdata: Path, tesseract: Path | None) -> Path | None:
    if tesseract is None:
        return None
    installed = tesseract.parent / "tessdata"
    if not (installed / "configs" / "hocr").is_file():
        return None
    files = sorted(tessdata.glob("*.traineddata"))
    settings = [installed / name for name in ("configs", "tessconfigs") if (installed / name).is_dir()]
    sources = files + sorted(file for folder in settings for file in folder.rglob("*") if file.is_file())
    fingerprint = hashlib.sha256()
    for source in sources:
        stat = source.stat()
        fingerprint.update(f"{source.resolve()}\0{stat.st_size}\0{stat.st_mtime_ns}\n".encode())
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache") / "NoronhaMarkdown" / "tessdata"
    override = os.environ.get("NORONHA_TESSDATA_CACHE")
    if override:
        base = Path(override)
    target = base / fingerprint.hexdigest()[:24]
    if target.is_dir():
        return target
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as directory:
        staged = Path(directory) / "tessdata"
        staged.mkdir()
        for file in files:
            if override:
                shutil.copy2(file, staged / file.name)
                continue
            try:
                os.link(file, staged / file.name)
            except OSError:
                shutil.copy2(file, staged / file.name)
        for folder in settings:
            shutil.copytree(folder, staged / folder.name)
        try:
            staged.rename(target)
        except OSError:
            if not target.is_dir():
                raise
    return target


def _find_tesseract(config: AppConfig) -> Path | None:
    candidates: list[Path] = []
    if config.tesseract_cmd:
        candidates.append(_resolve_app_relative_path(config.tesseract_cmd))

    bundled = resource_path("resources", "tesseract", "tesseract")  # embutido no app do Mac
    if bundled.is_file():
        candidates.append(bundled)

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
