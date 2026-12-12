from __future__ import annotations

from pathlib import Path
from threading import Event

from PIL import Image, ImageOps

from config import AppConfig
from converters.common import ConversionResult, check_cancel
from converters.ocr import image_to_text
from postprocess import page_heading


def convert_image(path: Path, config: AppConfig, *, cancel: Event | None = None) -> ConversionResult:
    with Image.open(path) as image:
        count = image.n_frames if image.format == "TIFF" else 1
        pages = []
        for index in range(count):
            check_cancel(cancel)
            image.seek(index)
            with ImageOps.exif_transpose(image) as upright:
                pages.append(image_to_text(upright, config, cancel=cancel).strip())
        text = pages[0] if count == 1 else "\n\n".join(
            f"{page_heading(i, config.compact_page_marks)}\n\n" + (value or "[Sem texto extraído nesta página.]")
            for i, value in enumerate(pages, 1)
        )

    if not any(pages):
        raise RuntimeError("OCR não retornou texto para a imagem.")

    markdown = f"# {path.stem}\n\n{text.strip()}\n"
    return ConversionResult(markdown=markdown, method="image-ocr", used_ocr=True,
                            pages=count if count > 1 else 0)
