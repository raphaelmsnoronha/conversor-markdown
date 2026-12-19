import unittest

import fitz

from config import AppConfig
from converters.pdf_converter import _classify_pages, _render_page, _repair_legacy_tables


class PageTriageTests(unittest.TestCase):
    def test_restores_text_above_table_and_keeps_merged_text_once(self):
        markdown = "|Introdução|Col2|Col3|\n|---|---|---|\n|Título|Título|Título|\n|A|B|C|"
        self.assertEqual(_repair_legacy_tables(markdown),
                         "Introdução\n\n|Título|||\n|---|---|---|\n|A|B|C|")
        regular = "|Um|Dois|\n|---|---|\n|Título|Título|"
        self.assertEqual(_repair_legacy_tables(regular), regular)
        single_column = "|Coluna|\n|---|\n|Valor|"
        self.assertEqual(_repair_legacy_tables(single_column), single_column)
    def test_pdf_text_scan_and_mixed_pages(self):
        with fitz.open() as document:
            page = document.new_page()
            page.insert_text((50, 50), "Conteúdo digital do documento")
            pixel = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 1, 1), False)
            pixel.clear_with(160)
            scan = document.new_page()
            scan.insert_image(scan.rect, pixmap=pixel, keep_proportion=False)
            mixed = document.new_page()
            mixed.insert_image(mixed.rect, pixmap=pixel, keep_proportion=False)
            mixed.insert_text((30, 40), "Tribunal de Justiça do Estado de Minas Gerais")
            mixed.insert_text((30, 800), "Assinado eletronicamente por: Nome completo")
            mixed.set_rotation(90)

            config = AppConfig()
            self.assertEqual(_classify_pages(document, config, False), {0: "texto", 1: "ocr", 2: "mista"})
            self.assertEqual(_classify_pages(document, config, True), dict.fromkeys(range(3), "ocr"))

            mixed.set_rotation(0)
            image, above, below = _render_page(mixed, "mista", AppConfig(pdf_render_dpi=72))
            with image:
                self.assertEqual(image.getpixel((45, 36)), (255, 255, 255))
                self.assertEqual(image.getpixel((45, 150)), (160, 160, 160))
            self.assertEqual(above, ["Tribunal de Justiça do Estado de Minas Gerais"])
            self.assertEqual(below, ["Assinado eletronicamente por: Nome completo"])

    def test_empty_page_and_vector_only_page(self):
        with fitz.open() as document:
            document.new_page()
            page = document.new_page()
            page.draw_rect(fitz.Rect(30, 30, 80, 90))
            self.assertEqual(_classify_pages(document, AppConfig(), False), {0: "branca", 1: "ocr"})
