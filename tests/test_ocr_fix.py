import unittest

from converters.ocr_fix import fix_legal_ocr


class LegalOCRTests(unittest.TestCase):
    def test_legal_symbols_and_counts(self):
        original = "na 2º Vara Cível\nart. 5o,\n8 2º, da Lei n° 8.078/90"
        expected = "na 2ª Vara Cível\nart. 5º,\n§ 2º, da Lei nº 8.078/90"
        self.assertEqual(fix_legal_ocr(original), (expected, 4))
        self.assertEqual(fix_legal_ocr(expected), (expected, 0))

    def test_section_before_law_and_document_identifier(self):
        self.assertEqual(fix_legal_ocr("Processo no 5001234; S 2o do CPC; 3a Turma"),
                         ("Processo nº 5001234; § 2º do CPC; 3ª Turma", 4))

    def test_ordinary_text_and_numbers_are_preserved(self):
        text = ("no 2º grau, 30 °C e 30°C; 8 2º andares; R$ 8,00; das 2 a 4 varas; "
                "art. 12o; 82º da Lei")
        self.assertEqual(fix_legal_ocr(text), (text, 0))
