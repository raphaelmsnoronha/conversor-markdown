from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConversionResult:
    markdown: str
    method: str
    used_ocr: bool = False
