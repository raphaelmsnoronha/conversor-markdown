import unittest
from datetime import datetime

from converters.excel_converter import _cell_to_text, _escape_markdown_cell, sniff_csv_delimiter


class ExcelTests(unittest.TestCase):
    def test_sniffs_supported_delimiters(self):
        for delimiter in (";", ",", "\t", "|"):
            with self.subTest(delimiter=delimiter):
                text = f"Data{delimiter}Valor\n2026-03-01{delimiter}\"R$ 1.235,56\"\n"
                self.assertEqual(sniff_csv_delimiter(text), delimiter)

    def test_falls_back_to_first_record_and_ignores_quoted_delimiters(self):
        text = 'data;"nota, com, várias, vírgulas";valor\nregistro irregular\n'
        self.assertEqual(sniff_csv_delimiter(text), ";")
        self.assertEqual(sniff_csv_delimiter("coluna única\nlinha"), ",")

    def test_preserves_cell_newlines_and_meaningful_time(self):
        self.assertEqual(_escape_markdown_cell("Linha\r\nquebrada"), "Linha<br>quebrada")
        self.assertEqual(_cell_to_text(datetime(2026, 1, 15)), "2026-01-15")
        self.assertEqual(_cell_to_text(datetime(2026, 1, 15, 9)), "2026-01-15 09:00:00")
