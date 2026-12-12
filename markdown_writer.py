from __future__ import annotations

from pathlib import Path

from config import AppConfig


def build_output_path(source: Path, config: AppConfig) -> Path:
    if config.output_mode != "same_folder":
        raise ValueError(f"output_mode inválido ou ainda não suportado: {config.output_mode}")

    output_dir = Path(config.output_dir).expanduser() if config.output_dir else source.parent
    candidate = output_dir / f"{source.stem}.md"
    if config.overwrite or not candidate.exists():
        return candidate

    index = 1
    while True:
        numbered = output_dir / f"{source.stem} ({index}).md"
        if not numbered.exists():
            return numbered
        index += 1


def write_markdown(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.strip()
    if normalized:
        normalized += "\n"
    path.write_text(normalized, encoding="utf-8")
