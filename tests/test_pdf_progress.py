import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz  # noqa: E402

from config import load_config  # noqa: E402
from converters.pdf_converter import _markdown_pages  # noqa: E402


class TextProgressTests(unittest.TestCase):
    def test_digital_pages_report_progress_in_blocks(self):
        document = fitz.open()
        for number in range(25):
            document.new_page().insert_text((72, 72), f"Pagina numero {number + 1} com texto digital.")
        messages = []
        pages = _markdown_pages(document, load_config(), list(range(25)), [], threading.Event(), messages.append)
        self.assertEqual(len(pages), 25)
        self.assertIn("numero 25", pages[24])
        self.assertEqual(messages, ["Texto: página 10 de 25", "Texto: página 20 de 25", "Texto: página 25 de 25"])

    def test_cancel_stops_between_blocks(self):
        from converters.common import ConversionCancelled

        document = fitz.open()
        for _ in range(25):
            document.new_page().insert_text((72, 72), "texto")
        cancel = threading.Event()

        def progress(message):
            cancel.set()

        with self.assertRaises(ConversionCancelled):
            _markdown_pages(document, load_config(), list(range(25)), [], cancel, progress)


if __name__ == "__main__":
    unittest.main()
