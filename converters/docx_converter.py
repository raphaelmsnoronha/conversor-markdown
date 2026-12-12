from __future__ import annotations

from pathlib import Path

from markdownify import markdownify as html_to_markdown
import mammoth

from converters.common import ConversionResult


def convert_docx(path: Path) -> ConversionResult:
    with path.open("rb") as file:
        result = mammoth.convert_to_html(file)

    markdown = html_to_markdown(
        result.value,
        heading_style="ATX",
        bullets="-",
        strip=["span"],
    )

    # Avisos de estilo ("Unrecognised paragraph style") são ruído: só gastam leitura da IA.
    relevant = [m for m in result.messages if "style" not in m.message.lower()]
    if relevant:
        notes = "\n".join(f"- {message.message}" for message in relevant)
        markdown = f"{markdown.rstrip()}\n\n<!-- Avisos da conversão DOCX:\n{notes}\n-->\n"

    return ConversionResult(markdown=markdown, method="docx-mammoth")
