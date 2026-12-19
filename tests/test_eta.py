import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eta import file_units_done, format_duration, page_fraction, remaining_seconds, work_units  # noqa: E402


class EtaTests(unittest.TestCase):
    def test_page_fraction_reads_ocr_progress(self):
        self.assertAlmostEqual(page_fraction("OCR: página 12 de 80"), 0.15)
        self.assertEqual(page_fraction("OCR: pagina 5 de 5"), 1.0)

    def test_page_fraction_ignores_other_messages(self):
        self.assertIsNone(page_fraction("Lendo 40 página(s)…"))
        self.assertIsNone(page_fraction("OCR de 40 página(s)… 00:10"))
        self.assertIsNone(page_fraction(""))
        self.assertIsNone(page_fraction("OCR: página 1 de 0"))

    def test_file_units_done_counts_only_scanned_pages(self):
        # PDF de 100 páginas, 2 escaneadas: 98 digitais já lidas + 1 do OCR
        self.assertEqual(file_units_done(100, 1, 2), 99)
        self.assertEqual(file_units_done(40, 10, 40), 10)
        self.assertEqual(file_units_done(1, 1, 3), 1)  # nunca passa do peso do arquivo

    def test_remaining_uses_average_rate(self):
        self.assertAlmostEqual(remaining_seconds(60, 10, 40), 180)
        self.assertEqual(remaining_seconds(60, 40, 40), 0.0)

    def test_remaining_waits_for_data(self):
        self.assertIsNone(remaining_seconds(1, 1, 10))
        self.assertIsNone(remaining_seconds(60, 0, 10))
        self.assertIsNone(remaining_seconds(60, 1, 0))

    def test_format_duration(self):
        self.assertEqual(format_duration(0), "00:00")
        self.assertEqual(format_duration(75.4), "01:15")
        self.assertEqual(format_duration(3725), "1h02min")
        self.assertEqual(format_duration(-5), "00:00")

    def test_work_units(self):
        import fitz

        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "a.pdf"
            with fitz.open() as document:
                for _ in range(3):
                    document.new_page()
                document.save(pdf)
            self.assertEqual(work_units(pdf), 3)
            broken = Path(tmp) / "b.pdf"
            broken.write_bytes(b"nao e pdf")
            self.assertEqual(work_units(broken), 1)
            self.assertEqual(work_units(Path(tmp) / "c.docx"), 1)


if __name__ == "__main__":
    unittest.main()
