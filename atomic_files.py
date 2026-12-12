from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile


@contextmanager
def staged_text(path: Path, content: str) -> Iterator[Path]:
    """Prepara o texto na mesma pasta do destino, para publicação atômica."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".md-noronha-", delete=False
        ) as file:
            temporary = Path(file.name)
            file.write(content)
        yield temporary
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
