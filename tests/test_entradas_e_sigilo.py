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



class RegressaoAuditoriaTests(unittest.TestCase):
    def test_txt_utf16_e_binario(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "u.txt"
            path.write_text("Ação de cobrança", encoding="utf-16")
            self.assertIn("Ação de cobrança", convert_text(path).body)
            path.write_bytes(b"abc\x00\x00def")
            with self.assertRaises(Exception):
                convert_text(path)

    def test_log_sem_nome_solto_na_excecao(self):
        import sys
        try:
            raise ValueError("Falha em peticao inicial (2).pdf")
        except ValueError:
            record = logging.LogRecord("x", 40, "x", 1, "Falha ao converter arquivo", (), sys.exc_info())
        _PrivacyFilter().filter(record)
        self.assertNotIn("peticao", record.exc_text)
        self.assertIn("ValueError", record.exc_text)




class RegressaoMotorTests(unittest.TestCase):
    def test_entrada_md_nunca_e_sobrescrita(self):
        from dataclasses import replace
        from markdown_writer import write_unique_markdown
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "nota.md"
            source.write_text("original", encoding="utf-8")
            out = write_unique_markdown(source, "novo", replace(AppConfig(), overwrite=True))
            self.assertNotEqual(out.resolve(), source.resolve())
            self.assertEqual(source.read_text(encoding="utf-8"), "original")

    def test_mhtml_com_duas_paginas_e_charset_estranho(self):
        parts = "".join(
            f"--X\nContent-Type: text/html; charset={cs}\n\n<html><body><p>{word}</p></body></html>\n"
            for cs, word in (("utf-8", "Primeira"), ("x-inexistente", "Segunda")))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.mhtml"
            path.write_text('MIME-Version: 1.0\nContent-Type: multipart/related; boundary="X"\n\n' + parts + "--X--\n",
                            encoding="utf-8")
            body = convert_text(path).body
            self.assertIn("Primeira", body)
            self.assertIn("Segunda", body)


if __name__ == "__main__":
    unittest.main()
