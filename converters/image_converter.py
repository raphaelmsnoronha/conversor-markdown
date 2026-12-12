from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

from config import AppConfig
from converters.common import ConversionResult
from converters.ocr import image_to_text


def convert_image(path: Path, config: AppConfig) -> ConversionResult:
    with Image.open(path) as image:
        count = image.n_frames if image.format == "TIFF" else 1
        pages = []
        for index in range(count):
            image.seek(index)
            with ImageOps.exif_transpose(image) as upright:
                pages.append(image_to_text(upright, config).strip())
        text = pages[0] if count == 1 else "\n\n".join(
            f"## Página {i}\n\n" + (value or "[Sem texto extraído nesta página.]")
            for i, value in enumerate(pages, 1)
        )

    if not any(pages):
        raise RuntimeError("OCR não retornou texto para a imagem.")

    markdown = f"# {path.stem}\n\n{text.strip()}\n"
    return ConversionResult(markdown=markdown, method="image-ocr", used_ocr=True)
