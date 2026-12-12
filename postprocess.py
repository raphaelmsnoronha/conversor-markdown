"""Limpeza do Markdown para uso em IA: funções puras (texto entra, texto sai)."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime

CNJ_PATTERN = re.compile(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b")

# Paginação pura: sai mesmo sem repetição, mas só na borda da página.
_PAGINATION = (
    re.compile(r"^Num\.\s*\d+\s*-\s*P[áa]g\.\s*\d+$", re.IGNORECASE),
    re.compile(r"^P[áa]g(ina|\.)?\s*\d+\s*(de|/)\s*\d+$", re.IGNORECASE),
)

_EDGE_LINES = 3  # quantas linhas do topo e do fim de cada página são examinadas
_MIN_PAGES = 4  # abaixo disso não dá para dizer o que é repetição
_MIN_SHARE = 0.6  # a linha precisa aparecer em 60% das páginas


def estimate_tokens(text: str) -> int:
    """Estimativa grosseira para português (cerca de 3,5 caracteres por token)."""
    return round(len(text) / 3.5)


def format_tokens(tokens: int) -> str:
    if tokens >= 1_000_000:
        return f"≈ {tokens / 1_000_000:.1f} mi".replace(".", ",")
    if tokens >= 10_000:
        return f"≈ {round(tokens / 1000)} mil"
    if tokens >= 1000:
        return f"≈ {tokens / 1000:.1f} mil".replace(".", ",")
    return f"≈ {tokens}"


def page_heading(number: int, compact: bool) -> str:
    return f"[p. {number}]" if compact else f"## Página {number}"


def detect_cnj(text: str) -> str:
    """Número de processo (padrão CNJ) mais citado no começo do texto."""
    found = CNJ_PATTERN.findall(text[:20000])
    return Counter(found).most_common(1)[0][0] if found else ""


# ---------------------------------------------------------------- cabeçalho/rodapé

def _key(line: str) -> str:
    """Forma comparável da linha: sem marcação, espaços únicos, números viram '#'."""
    text = re.sub(r"[*_`#>]", "", line)
    text = re.sub(r"\d+", "#", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _edge_indexes(lines: list[str]) -> list[int]:
    """Linhas do topo e do fim da página; em página curta a borda encolhe (ou some)."""
    filled = [index for index, line in enumerate(lines) if line.strip()]
    size = min(_EDGE_LINES, len(filled) // 4)
    return filled[:size] + filled[-size:] if size else []


def _candidate(line: str) -> bool:
    stripped = line.strip()
    # Linha de tabela pode ser o cabeçalho de uma tabela que continua na outra página.
    return bool(stripped) and not stripped.startswith("|")


def clean_page_furniture(pages: list[str]) -> tuple[list[str], list[str]]:
    """Tira cabeçalhos e rodapés repetidos (tribunal, paginação, carimbo de assinatura).

    Só olha as 3 primeiras e as 3 últimas linhas de cada página e só remove o que se
    repete em pelo menos 60% delas. A primeira ocorrência de cada linha é mantida, então
    nome do tribunal, número do processo e assinatura continuam no texto uma vez.
    Devolve as páginas limpas e exemplos do que saiu.
    """
    split = [page.split("\n") for page in pages]
    filled_pages = sum(1 for page in pages if page.strip())

    repeated: set[str] = set()
    if filled_pages >= _MIN_PAGES:
        counts: Counter[str] = Counter()
        for lines in split:
            keys = {_key(lines[i]) for i in _edge_indexes(lines) if _candidate(lines[i])}
            counts.update(key for key in keys if key)
        threshold = max(3, filled_pages * _MIN_SHARE)
        for key, count in counts.items():
            # Chave curta demais ("#", "a") só vale se for número de página isolado.
            if count >= threshold and (len(key) >= 6 or re.fullmatch(r"[-–—. ]*#[-–—. ]*", key)):
                repeated.add(key)

    removed: dict[str, str] = {}
    seen: set[str] = set()
    cleaned: list[str] = []
    for lines in split:
        drop: set[int] = set()
        for index in _edge_indexes(lines):
            line = lines[index]
            if not _candidate(line):
                continue
            plain = re.sub(r"[*_`#>]", "", line).strip()
            key = _key(line)
            if any(pattern.match(plain) for pattern in _PAGINATION):
                drop.add(index)
                removed.setdefault(key, plain)
            elif key in repeated:
                if key in seen:  # a primeira ocorrência fica: nada de informação se perde
                    drop.add(index)
                    removed.setdefault(key, plain)
                seen.add(key)
        kept = [line for index, line in enumerate(lines) if index not in drop]
        cleaned.append(re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip())
    return cleaned, list(removed.values())


# ---------------------------------------------------------------- mascarar dados

_MASKS = (
    (re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)"), "[CNPJ]"),
    (re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)"), "[CPF]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[E-MAIL]"),
    (re.compile(r"(?<![\d.])(?:\(\d{2}\)\s?|\d{2}\s)9?\d{4}-\d{4}(?!\d)"), "[TELEFONE]"),
)


def mask_data(text: str, names: dict[str, str] | None = None) -> tuple[str, int]:
    """Mascara CPF, CNPJ, e-mail e telefone formatados, e troca os nomes informados.

    Não encontra nomes sozinho, nem RG, endereço ou documento sem pontuação: o
    resultado precisa de conferência antes de sair do escritório.
    """
    total = 0
    for pattern, label in _MASKS:
        text, count = pattern.subn(label, text)
        total += count
    for original, replacement in sorted((names or {}).items(), key=lambda item: -len(item[0])):
        if not original.strip():
            continue
        pattern = re.compile(r"(?<!\w)" + re.escape(original.strip()) + r"(?!\w)", re.IGNORECASE)
        text, count = pattern.subn(str(replacement), text)
        total += count
    return text, total


# ---------------------------------------------------------------- cabeçalho YAML

def _yaml_text(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def front_matter(fields: dict[str, object]) -> str:
    lines = ["---"]
    for key, value in fields.items():
        if value is None or value == "" or value == 0 and not isinstance(value, bool):
            continue
        if isinstance(value, bool):
            rendered = "true" if value else "false"
        elif isinstance(value, int):
            rendered = str(value)
        else:
            rendered = _yaml_text(str(value))
        lines.append(f"{key}: {rendered}")
    lines.append("---")
    return "\n".join(lines)


def document_front_matter(
    name: str, method: str, used_ocr: bool, pages: int, text: str, masked: bool
) -> str:
    return front_matter(
        {
            "origem": name,
            "convertido_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "metodo": method,
            "ocr": used_ocr,
            "paginas": pages,
            "processo": detect_cnj(text),
            "tokens_aprox": estimate_tokens(text),
            "dados_mascarados": True if masked else None,
        }
    )
