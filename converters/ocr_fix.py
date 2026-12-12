"""Corrige símbolos confundidos pelo OCR em referências jurídicas."""
from __future__ import annotations

import re

_FEMININE = (
    r"Vara|Turma|Câmara|Camara|Seção|Secao|Subseção|Região|Regiao|Instância|Instancia|"
    r"Promotoria|Procuradoria|Defensoria|Delegacia|Zona|Junta|Circunscrição|Cláusula|"
    r"Clausula|Parcela|Sessão|Via|Edição|Etapa"
)
_RULES = (
    (rf"\b(\d{{1,3}})[ºo°a](?=\s+(?:{_FEMININE})\b)", r"\1ª"),
    (r"(?<=\d)°(?!\s?[CF]\b)", "º"),
    (r"\b(n)[°0](?=\s?\d)", r"\1º"),
    (r"\b(Lei|Decreto(?:-Lei)?|Processo|Autos|Súmula|Resolução|Portaria|Provimento|"
     r"Enunciado|Ofício|Protocolo)(\s+(?:(?:Complementar|Federal|Estadual|Municipal)\s+)?)"
     r"no(?=\s+\d[\d.\-/]{2,})", r"\1\2nº"),
)
_SECTION = re.compile(r"(?<![\w.,/$-])(?:8(?=\s)|[$S])(?=\s?\d{1,2}[ºo°](?!\w))", re.I)
_AFTER_CITATION = re.compile(
    r"(?:\barts?\.?\s*\d+[ºo°]?(?:-[A-Z])?|\bcaput|\binciso\s+[IVXLC]+|§\s?\d+[ºo°]?)"
    r"\s*(?:,|\be)?\s*$", re.I,
)
_BEFORE_LAW = re.compile(
    r"\s?\d{1,2}[ºo°],?\s+d[aoe]s?\s+(?:Lei|art|CF|CPC|CC|CLT|CDC|CTN|Código|Constituição|Decreto)\b",
    re.I,
)


def fix_legal_ocr(text: str) -> tuple[str, int]:
    count = 0
    for pattern, replacement in _RULES:
        text, changes = re.subn(pattern, replacement, text, flags=re.I)
        count += changes

    def section(match: re.Match[str]) -> str:
        nonlocal count
        before = text[max(0, match.start() - 100):match.start()]
        if not before.rstrip().endswith("R$") and (
            _AFTER_CITATION.search(before) or _BEFORE_LAW.match(text, match.end())
        ):
            count += 1
            return "§"
        return match[0]

    text = _SECTION.sub(section, text)
    text, changes = re.subn(r"(\barts?\.?\s*|§\s*)([1-9])o\b", r"\1\2º", text, flags=re.I)
    return text, count + changes


def legal_fix_warning(count: int) -> str:
    return f"OCR: {count} correções de º/ª/§"
