import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import banco
import processo
from config import AppConfig
from conversion import save_markdown

SEP = ("[p. {p}]\n\nPÁGINA DE SEPARAÇÃO\n(Gerada automaticamente pelo sistema.)\n\n**Evento {e}**\n\nEvento:\n{d}\n\n"
       "Data:\n0{e}/03/2026 10:00:00\n\nUsuário:\nabc - FULANO\n\nProcesso:\n5000001-11.2026.8.13.0525/MG\n\n"
       "Sequência Evento:\n{e}\n\n")
TEXT = ("# proc\n\n" + "[p. 1]\n\nCapa do processo\n\n" + SEP.format(p=2, e=1, d="DISTRIBUÍDO POR SORTEIO")
        + "[p. 3]\n\nPetição inicial sobre bateria com defeito\n\n" + SEP.format(p=4, e=2, d="SENTENÇA")
        + "[p. 5]\n\nJulgo procedente o pedido\n\n[p. 6]\n\nPublique-se\n")


class ProcessoTests(unittest.TestCase):
    def test_formato_com_documento_e_sequencia(self):
        sep = ("[p. 1]\n\n**PÁGINA DE SEPARAÇÃO**\n_(Gerada automaticamente pelo sistema.)_\n\n## **Documento 1**\n\n"
               "**Tipo documento:**\n\nPETIÇÃO INICIAL\n\n**Evento:**\n\nDISTRIBUÍDO\n\n**Data:**\n\n"
               "01/03/2026 10:00:00\n\n**Sequência Evento:**\n\n7\n\n[p. 2]\n\ntexto\n")
        piece = processo.dividir(sep)[0]
        self.assertEqual((piece.evento, piece.descricao), (7, "PETIÇÃO INICIAL - DISTRIBUÍDO"))

    def test_divide_sem_perder_texto(self):
        pieces = processo.dividir(TEXT)
        self.assertEqual([(p.evento, p.pag_ini, p.pag_fim) for p in pieces], [(0, 1, 1), (1, 3, 3), (2, 5, 6)])
        self.assertEqual(pieces[2].descricao, "SENTENÇA")
        self.assertEqual(pieces[2].data, "02/03/2026")
        self.assertEqual("".join(p.texto for p in pieces).split(), TEXT.split())
        self.assertEqual(processo.dividir("[p. 1]\n\ntexto comum"), [])

    def test_grava_indice_banco_e_busca(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "processo.pdf"
            bank = Path(tmp) / "banco"
            config = replace(AppConfig(), banco_pasta=str(bank))
            out = save_markdown(source, TEXT, config=config)
            save_markdown(source, TEXT, config=config)  # reconverter não duplica
            index = (out.with_name("processo - eventos") / "000 - INDICE.md").read_text(encoding="utf-8")
            self.assertIn("SENTENÇA", index)
            found = banco.buscar(bank, "julgo procedente")
            self.assertEqual(len(found), 1)
            self.assertEqual((found[0]["evento"], found[0]["pagina"]), (2, 5))
            self.assertIn("»", found[0]["trecho"])
            self.assertEqual(banco.buscar(bank, 'bateria" OR ('), [])

class PjeTests(unittest.TestCase):
    def test_divide_pdf_do_pje(self):
        import pymupdf
        from converters.pdf_converter import convert_pdf
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pje.pdf"
            with pymupdf.open() as doc:
                for ident, number, body in ((111111, 1, "PETICAO INICIAL"), (111111, 2, "continua o pedido"),
                                            (222222, 1, "SENTENCA julgo procedente")):
                    page = doc.new_page()
                    page.insert_text((60, 90), body)
                    page.insert_text((60, page.rect.height - 40),
                                     f"Assinado eletronicamente por: FULANO - 05/03/2025 10:00:00\n"
                                     f"Num. {ident} - Pág. {number}")
                doc.save(path)
            md = convert_pdf(path, AppConfig()).markdown
            pieces = processo.dividir(md)
            self.assertEqual([(p.evento, p.pag_ini, p.pag_fim, p.data) for p in pieces],
                             [(111111, 1, 2, "05/03/2025"), (222222, 3, 3, "05/03/2025")])
            self.assertIn("PETICAO", pieces[0].descricao)
            self.assertEqual("".join(p.texto for p in pieces).split(), md.split())
            folder = processo.gravar(md, Path(tmp) / "eventos")
            self.assertIn("| Id |", (folder / "000 - INDICE.md").read_text(encoding="utf-8"))

    def test_peca_gigante_sai_em_partes(self):
        big = "".join(f"[p. {n}]\n\n" + "palavra " * 2000 + "\n\n" for n in range(1, 11))
        piece = processo.Peca(1, "Laudo", "", 1, 10, big)
        parts = processo._parts(piece)
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(p.texto for p in parts), big)
        self.assertEqual(parts[-1].pag_fim, 10)


class AnotacaoTests(unittest.TestCase):
    def test_comentario_em_balao_vai_para_o_texto(self):
        import pymupdf
        from converters.pdf_converter import convert_pdf
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nota.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page()
                page.insert_text((60, 90), "Contrato ficticio com texto digital suficiente para leitura direta")
                page.add_text_annot((300, 300), "Revisar a clausula quinta")
                doc.save(path)
            self.assertIn("Comentário no PDF: Revisar a clausula quinta", convert_pdf(path, AppConfig()).markdown)


class ValoresTests(unittest.TestCase):
    def test_valor_que_some_reprova_a_pagina(self):
        from unittest import mock
        import pymupdf
        import pymupdf4llm
        from converters.pdf_converter import convert_pdf
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tabela.pdf"
            with pymupdf.open() as doc:
                page = doc.new_page()
                for row in range(30):
                    page.insert_text((50, 60 + row * 15), f"parcela numero valor {1000 + row},{row:02d}")
                doc.save(path)
            semvalor = [{"text": "parcela numero valor " * 30}]
            with mock.patch.object(pymupdf4llm, "to_markdown", return_value=semvalor):
                md = convert_pdf(path, AppConfig()).markdown
            self.assertIn("1029,29", md)


if __name__ == "__main__":
    unittest.main()
