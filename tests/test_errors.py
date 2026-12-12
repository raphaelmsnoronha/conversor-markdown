import unittest
import zipfile
from pathlib import Path

from errors import friendly_error


class FriendlyErrorTests(unittest.TestCase):
    source = Path("processo.pdf")

    def test_preserves_actionable_portuguese_message(self):
        for message in ("PDF protegido por senha.", "Nenhuma página retornou texto.",
                        "OCR não retornou texto para a imagem.", "Planilha sem conteúdo legível para Markdown."):
            with self.subTest(message=message):
                error = RuntimeError(message)
                self.assertIs(friendly_error(error, self.source), error)

    def test_strips_technical_messages_and_paths(self):
        for error, expected in (
            (PermissionError(r"Permission denied: C:\dados\processo.pdf"), "permissão de leitura"),
            (RuntimeError(r"code=4: not a dict (null) at C:\dados\processo.pdf"), "danificado"),
            (zipfile.BadZipFile("File is not a zip file"), "corrompido"),
            (MemoryError(), "Faltou memória"),
            (ValueError("Failed to open file"), "logs/app.log"),
        ):
            with self.subTest(error=error):
                message = str(friendly_error(error, self.source))
                self.assertIn(expected, message)
                self.assertNotIn("processo.pdf", message)
