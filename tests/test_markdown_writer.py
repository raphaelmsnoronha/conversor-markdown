import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from unittest.mock import patch

from atomic_files import staged_text
from config import AppConfig
from converters.common import ConversionCancelled
from markdown_writer import write_markdown, write_unique_markdown


class MarkdownWriterTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.source = self.folder / "contrato.pdf"

    def test_concurrent_writers_preserve_all_outputs(self):
        barrier = Barrier(2)
        expected = self.folder / "contrato.md"
        expected.write_text("anterior", encoding="utf-8")

        @contextmanager
        def stage_together(path, content):
            with staged_text(path, content) as temporary:
                barrier.wait(timeout=5)
                yield temporary

        def write(content):
            return write_unique_markdown(self.source, content, AppConfig())

        with patch("markdown_writer.staged_text", stage_together), ThreadPoolExecutor(2) as executor:
            paths = list(executor.map(write, ["primeiro", "segundo"]))
        self.assertEqual({path.name for path in paths}, {"contrato (1).md", "contrato (2).md"})
        self.assertEqual([path.read_text(encoding="utf-8") for path in paths], ["primeiro\n", "segundo\n"])
        self.assertEqual(expected.read_text(encoding="utf-8"), "anterior")
        self.assertCountEqual(self.folder.iterdir(), [expected, *paths])

    def test_overwrite_respects_reserved_batch_names_and_existing_suffixes(self):
        existing = self.folder / "contrato.md"
        existing.write_text("anterior", encoding="utf-8")
        reserved = self.folder / "contrato (1).md"
        reserved.write_text("numerado", encoding="utf-8")
        taken = set()
        config = AppConfig(overwrite=True)
        first = write_unique_markdown(self.source, "primeiro", config, taken)
        second = write_unique_markdown(self.source.with_suffix(".docx"), "segundo", config, taken)
        self.assertEqual(first, existing)
        self.assertEqual(second.name, "contrato (2).md")
        self.assertEqual(taken, {first, second})
        self.assertEqual(first.read_text(encoding="utf-8"), "primeiro\n")
        self.assertEqual(reserved.read_text(encoding="utf-8"), "numerado")

    def test_cancel_after_staging_preserves_previous_file(self):
        target = self.folder / "contrato.md"
        target.write_text("anterior", encoding="utf-8")
        cancel = Event()

        @contextmanager
        def stage_and_cancel(path, content):
            with staged_text(path, content) as temporary:
                cancel.set()
                yield temporary

        for write in (
            lambda: write_markdown(target, "novo", cancel=cancel),
            lambda: write_unique_markdown(self.source, "novo", AppConfig(overwrite=True), cancel=cancel),
        ):
            with self.subTest(write=write):
                cancel.clear()
                with patch("markdown_writer.staged_text", stage_and_cancel), self.assertRaises(ConversionCancelled):
                    write()
                self.assertEqual(target.read_text(encoding="utf-8"), "anterior")
                self.assertEqual(list(self.folder.iterdir()), [target])

    def test_merged_output_refuses_wrong_extension_and_input_hard_link(self):
        self.source.write_text("original", encoding="utf-8")
        alias = self.folder / "atalho.md"
        os.link(self.source, alias)
        for target in (self.source, alias):
            with self.subTest(target=target), self.assertRaises(ValueError):
                write_markdown(target, "novo", inputs=(self.source,))
        self.assertEqual(self.source.read_text(encoding="utf-8"), "original")

    def test_publish_failure_preserves_previous_file(self):
        target = self.folder / "contrato.md"
        target.write_text("anterior", encoding="utf-8")
        with patch("markdown_writer.os.replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            write_markdown(target, "novo")
        self.assertEqual(target.read_text(encoding="utf-8"), "anterior")
        self.assertEqual(list(self.folder.iterdir()), [target])
