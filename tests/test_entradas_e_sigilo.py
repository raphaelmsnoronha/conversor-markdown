import logging
import tempfile
import unittest
from pathlib import Path

import fitz

from config import AppConfig
from conversion import convert_text
from converters.pdf_converter import convert_pdf
from logger import _PrivacyFilter


class EntradasESigiloTests(unittest.TestCase):
    def test_txt_e_md_com_acentos(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, encoding in (("a.txt", "cp1252"), ("b.md", "utf-8-sig")):
                path = Path(tmp) / name
                path.write_bytes("Ação *literal*".encode(encoding))
                self.assertIn("Ação *literal*", convert_text(path).body)

    def test_log_sem_caminho_nem_nome(self):
        try:
            raise ValueError(r"Falha em 'C:\Casos\Maria da Silva\peticao inicial.pdf'")
        except ValueError:
            import sys
            record = logging.LogRecord("x", 40, "x", 1, "Erro em %s",
                                       (Path(r"C:\Casos\contrato.docx"),), sys.exc_info())
        _PrivacyFilter().filter(record)
        text = record.getMessage() + record.exc_text.split("ValueError:")[-1]
        for secret in ("Maria", "peticao", "contrato"):
            self.assertNotIn(secret, text)

    def test_pagina_em_branco_nao_e_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.pdf"
            with fitz.open() as document:
                document.new_page().insert_text((50, 50), "Texto digital suficiente para a primeira pagina do teste")
                document.new_page()
                document.save(path)
            result = convert_pdf(path, AppConfig())
            self.assertIn("[Página em branco]", result.markdown)
            self.assertEqual(result.failed_pages, ())


if __name__ == "__main__":
    unittest.main()
