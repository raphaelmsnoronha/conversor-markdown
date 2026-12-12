from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from converters.common import ConversionResult


OPENPYXL_SUFFIXES = {".xlsx", ".xlsm", ".xltx", ".xltm"}
XLRD_SUFFIXES = {".xls"}
CSV_SUFFIXES = {".csv", ".tsv"}


def convert_excel(path: Path) -> ConversionResult:
    suffix = path.suffix.lower()
    if suffix in OPENPYXL_SUFFIXES:
        markdown = _convert_openpyxl_workbook(path)
        method = "excel-openpyxl"
    elif suffix in XLRD_SUFFIXES:
        markdown = _convert_xls_workbook(path)
        method = "excel-xlrd"
    elif suffix in CSV_SUFFIXES:
        markdown = _convert_delimited_file(path)
        method = "excel-csv"
    else:
        raise ValueError(f"Formato de planilha não suportado: {path.suffix}")

    if not markdown.strip():
        raise RuntimeError("Planilha sem conteúdo legível para Markdown.")
    return ConversionResult(markdown=markdown, method=method)


def _convert_openpyxl_workbook(path: Path) -> str:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        parts = [f"# {path.stem}"]
        for worksheet in workbook.worksheets:
            rows = _trim_table(
                [[_cell_to_text(cell.value) for cell in row] for row in worksheet.iter_rows()]
            )
            if rows:
                parts.append(f"\n\n## {worksheet.title}\n\n{_table_to_markdown(rows)}")
        return "".join(parts)
    finally:
        workbook.close()


def _convert_xls_workbook(path: Path) -> str:
    import xlrd

    workbook = xlrd.open_workbook(path)
    parts = [f"# {path.stem}"]
    for sheet in workbook.sheets():
        rows = _trim_table(
            [[_cell_to_text(sheet.cell_value(row, col)) for col in range(sheet.ncols)] for row in range(sheet.nrows)]
        )
        if rows:
            parts.append(f"\n\n## {sheet.name}\n\n{_table_to_markdown(rows)}")
    return "".join(parts)


def _convert_delimited_file(path: Path) -> str:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    data = path.read_bytes()
    text = _decode_text(data)
    rows = list(csv.reader(text.splitlines(), delimiter=delimiter))
    rows = _trim_table(rows)
    return f"# {path.stem}\n\n{_table_to_markdown(rows)}" if rows else ""


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _trim_table(rows: list[list[str]]) -> list[list[str]]:
    rows = [[cell.strip() for cell in row] for row in rows]
    while rows and not any(rows[-1]):
        rows.pop()
    if not rows:
        return []

    max_cols = max((len(row) for row in rows), default=0)
    normalized = [row + [""] * (max_cols - len(row)) for row in rows]

    while normalized and normalized[0] and not any(row[-1] for row in normalized):
        for row in normalized:
            row.pop()
    return normalized


def _table_to_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    header = rows[0]
    body = rows[1:]
    separator = ["---"] * len(header)
    lines = [_markdown_row(header), _markdown_row(separator)]
    lines.extend(_markdown_row(row) for row in body)
    return "\n".join(lines)


def _markdown_row(row: list[str]) -> str:
    return "| " + " | ".join(_escape_markdown_cell(cell) for cell in row) + " |"


def _escape_markdown_cell(value: str) -> str:
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def _cell_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
