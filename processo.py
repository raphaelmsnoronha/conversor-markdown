"""Divide o Markdown de um processo do eproc em uma peça por evento, com índice."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

_PAGE = re.compile(r"^(?:\[p\. (\d+)\]|## Página (\d+))[ \t]*$", re.M)
_SEPARATOR = re.compile(r"P[ÁA]GINA\s+DE\s+SEPARA[ÇC][ÃA]O\s*\(\s*Gerada\s+automaticamente", re.I)
_EVENT = re.compile(r"Sequ[êe]ncia\s+Evento\s*:\s*(\d+)", re.I)
_EVENT_TITLE = re.compile(r"\bEvento\s+(\d+)\b")
_KIND = re.compile(r"Tipo\s+(?:de\s+)?documento\s*:\s*(.+?)\s*(?:Evento\s*:|Data\s*:|$)", re.I)
_DESCRIPTION = re.compile(r"Evento\s*:\s*(.+?)\s*(?:Data\s*:|Usu[áa]rio\s*:|Processo\s*:|Sequ[êe]ncia\s+Evento|$)", re.I)
_DATE = re.compile(r"Data\s*:\s*(\d\d/\d\d/\d{4})", re.I)
_CNJ = re.compile(r"\b\d{7}-\d\d\.\d{4}\.\d\.\d\d\.\d{4}\b")


@dataclass
class Peca:
    evento: int
    descricao: str
    data: str
    pag_ini: int
    pag_fim: int
    texto: str

    @property
    def tokens(self) -> int:
        return math.ceil(len(self.texto) / 3.5)


def numero_processo(markdown: str) -> str:
    found = _CNJ.search(markdown)
    return found[0] if found else ""


def dividir(markdown: str) -> list[Peca]:
    """Uma peça por página separadora. Nenhum texto some: o que vem antes vira "Capa e início"."""
    marks = list(_PAGE.finditer(markdown))
    pieces: list[Peca] = []
    current = Peca(0, "Capa e início", "", 1, 0, markdown[:marks[0].start()] if marks else markdown)
    found = False
    for position, mark in enumerate(marks):
        number = int(mark[1] or mark[2])
        end = marks[position + 1].start() if position + 1 < len(marks) else len(markdown)
        page = markdown[mark.start():end]
        plain = " ".join(re.sub(r"[*#|_>]+", " ", page).split())
        separator = _SEPARATOR.search(plain)
        if not separator:
            current.texto += page
            current.pag_fim = number
            continue
        if found or current.pag_fim:
            pieces.append(current)
        found = True
        tail = plain[separator.end():]
        event = _EVENT.search(tail) or _EVENT_TITLE.search(tail)
        kind, description, date = _KIND.search(tail), _DESCRIPTION.search(tail), _DATE.search(tail)
        title = " - ".join(m[1].strip() for m in (kind, description) if m) or "Sem descrição"
        # A própria separadora fica no texto da peça: tem usuário e hora do protocolo.
        current = Peca(int(event[1]) if event else 0, title,
                       date[1] if date else "", number + 1, number, page)
    if not found:
        return []
    pieces.append(current)
    return pieces


def _safe(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name).strip(" .")[:60] or "Sem descricao"


def gravar(markdown: str, destino: Path) -> Path | None:
    """Grava as peças e o índice numa pasta nova. Devolve None se não for um processo."""
    pieces = dividir(markdown)
    if sum(piece.evento > 0 for piece in pieces) < 2:
        return None
    folder, number = destino, 0
    while True:
        try:
            folder.mkdir()
            break
        except FileExistsError:
            number += 1
            folder = destino.with_name(f"{destino.name} ({number})")
    rows = []
    for index, piece in enumerate(pieces, 1):
        name = f"{index:03d} - evento {piece.evento} - {_safe(piece.descricao)}.md"
        (folder / name).write_text(piece.texto.strip() + "\n", encoding="utf-8")
        pages = f"{piece.pag_ini}-{piece.pag_fim}" if piece.pag_fim > piece.pag_ini else str(piece.pag_ini)
        rows.append(f"| {name} | {piece.evento} | {piece.data} | {piece.descricao.replace('|', '/')} "
                    f"| {pages} | {piece.tokens} |")
    head = [f"# Índice do processo {numero_processo(markdown)}".rstrip(), "",
            f"{len(pieces)} peças, cerca de {sum(p.tokens for p in pieces)} tokens no total. "
            "Leia só as peças necessárias.", "",
            "| Arquivo | Evento | Data | Descrição | Páginas | Tokens |", "|---|---|---|---|---|---|"]
    (folder / "000 - INDICE.md").write_text("\n".join(head + rows) + "\n", encoding="utf-8")
    return folder
