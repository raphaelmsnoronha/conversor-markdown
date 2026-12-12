import unittest

from postprocess import clean_page_furniture, mask_data


class MaskDataTests(unittest.TestCase):
    def test_valid_documents_and_labeled_ocr_errors(self):
        text = (
            "cadastro 529.982.247-25.pdf 11.222.333/0001-81 00.000.000/e08g-12 "
            "CPF: 529.982.247-26 CNPJ nº 00.000.000/E08G-13 "
            "referências 529.982.247-26 00.000.000/E08G-13 000.000.000-00"
        )
        self.assertEqual(
            mask_data(text),
            ("cadastro [CPF].pdf [CNPJ] [CNPJ] CPF: [CPF] CNPJ nº [CNPJ] "
             "referências 529.982.247-26 00.000.000/E08G-13 000.000.000-00", 5),
        )

    def test_contact_data_and_protocol(self):
        text = "ana%arquivo@example.org (31) 999999999 (31)99999-9999 31 2345-6789 Protocolo n.º 31 1234-5678"
        self.assertEqual(mask_data(text), ("[E-MAIL] [TELEFONE] [TELEFONE] [TELEFONE] Protocolo n.º 31 1234-5678", 4))

    def test_cnj_is_protected_from_automatic_and_custom_masks(self):
        cnj = "5001234-56.2026.8.13.0525"
        text = f"processo_{cnj}_arquivo CPF: {cnj} — ANA SILVA"
        self.assertEqual(
            mask_data(text, {cnj: "PROCESSO", "Ana Silva": "PARTE"}),
            (f"processo_{cnj}_arquivo CPF: {cnj} — PARTE", 1),
        )


class PageFurnitureTests(unittest.TestCase):
    def test_only_recognized_repeated_edge_lines_and_pagination_are_removed(self):
        header = "**Tribunal de Justiça de Minas Gerais**"
        footer = "Assinado eletronicamente por: Maria"
        body = ("Cláusula repetida na borda\n" + "\n".join(f"Trecho de corpo {i}" for i in range(12))
                + "\n| Tabela | Valor |")
        pages = [f"{header}\n{body}\n{footer}\nPágina {i} de 4" for i in range(1, 5)]
        cleaned, removed = clean_page_furniture(pages)
        self.assertEqual(cleaned, [f"{header}\n{body}\n{footer}", body, body, body])
        self.assertIn("Página 1 de 4", removed)
        self.assertIn(footer, removed)

    def test_preserves_digit_variants_and_pje_document_ids(self):
        pages = [
            f"Valor da parcela: R$ {i}00,00\n"
            f"Assinado eletronicamente por: Servidor {1 if i < 4 else 2}\n"
            + "Conteúdo\n" * 10
            + f"**Num. {121 + i} - Pág. {i}**"
            for i in range(1, 5)
        ]
        cleaned, _ = clean_page_furniture(pages)
        self.assertEqual(cleaned, [page.rsplit(" - Pág.", 1)[0] + "**" for page in pages])

    def test_preserves_pagination_mentions_in_body(self):
        page = "Introdução\nA\nB\nPágina 12\nC\nD\nConclusão\nPág. 4"
        self.assertEqual(clean_page_furniture([page])[0], [page.rsplit("\n", 1)[0]])
