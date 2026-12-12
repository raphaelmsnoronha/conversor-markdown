import unittest
from xml.etree import ElementTree

from converters.docx_converter import _paragraph_text, _with_markdown_notes


class WordTests(unittest.TestCase):
    def test_footnote_and_endnote_keep_their_text(self):
        html = (
            '<p>A<sup><a href="#footnote-2" id="footnote-ref-2">[1]</a></sup>'
            '<sup><a href="#endnote-2" id="endnote-ref-2">[2]</a></sup></p>'
            '<ol><li id="footnote-2"><p>Nota <em>útil</em> '
            '<a href="#footnote-ref-2">↑</a></p></li></ol>'
            '<ol><li id="endnote-2"><p>Nota final <a href="#endnote-ref-2">↑</a></p></li></ol>'
        )
        markdown = _with_markdown_notes(html)
        self.assertIn("A[^1][^2]", markdown)
        self.assertIn("[^1]: Nota *útil*", markdown)
        self.assertIn("[^2]: Nota final", markdown)
        self.assertNotIn("↑", markdown)

    def test_footer_omits_cached_page_numbers(self):
        paragraph = ElementTree.fromstring(
            '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:r><w:t>Rodapé</w:t><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:instrText> PAGE </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/><w:t>7</w:t>'
            '<w:fldChar w:fldCharType="end"/></w:r>'
            '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:t>20</w:t></w:r></w:fldSimple>'
            '</w:p>'
        )
        self.assertEqual(_paragraph_text(paragraph), "Rodapé")
