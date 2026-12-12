# Conversor Universal para Markdown

Aplicativo Windows em Python para converter documentos do Office, PDFs, e-mails e imagens em Markdown. Ele pode funcionar por janela, por linha de comando ou em segundo plano com atalho global.

## Formatos suportados

- Word: `.docx`; também `.doc`, `.rtf` e `.odt` (precisa do LibreOffice instalado)
- PowerPoint: `.pptx` · Livros: `.epub` (via [MarkItDown](https://github.com/microsoft/markitdown))
- E-mails: `.eml` e Outlook `.msg`
- Excel e planilhas: `.xlsx`, `.xlsm`, `.xltx`, `.xltm`, `.xls`, `.csv`, `.tsv`
- PDF: `.pdf`
- HTML e páginas salvas: `.html`, `.htm`, `.xhtml`, `.mhtml`, `.mht`
- Imagens: `.png`, `.jpg`, `.jpeg`, `.webp`, `.tif`, `.tiff`, `.bmp`, `.gif`

## Instalação

Na pasta do projeto:

```powershell
python -m pip install -r requirements.txt
```

Para OCR, instale também o Tesseract OCR para Windows. Se o comando `tesseract` não ficar disponível automaticamente, preencha `tesseract_cmd` no `config.json`, por exemplo:

```json
"tesseract_cmd": "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
```

Para OCR em português, instale o pacote de idioma `por` do Tesseract.

## Uso manual

Para abrir a janela:

```powershell
python app.py
```

Na janela, adicione ou arraste um ou mais arquivos, escolha o tipo de conversão e clique em `Converter`. Use `Escolher pasta` para definir um destino persistente ou `Pasta de origem` para voltar ao padrão, que salva cada Markdown ao lado do arquivo original.

Para converter por comando:

```powershell
python app.py "C:\caminho\arquivo.pdf"
```

Também é possível escolher o modo:

```powershell
python app.py "C:\caminho\arquivo.pdf" --mode pdf_ocr
```

O `.md` será salvo na mesma pasta do arquivo original. Se já existir um arquivo com o mesmo nome, será criado `arquivo (1).md`, `arquivo (2).md` e assim por diante, salvo se `overwrite` estiver como `true`.
Ao escolher outra pasta na janela, o destino fica salvo em `config.json` e também é usado pelo atalho global e pelo menu de contexto. Deixe `output_dir` vazio para salvar junto da origem.

## Uso em segundo plano

```powershell
python app.py --background
```

Com o aplicativo aberto, selecione um arquivo no Windows Explorer e pressione o atalho configurado em `config.json`.
O app também mostra um ícone na bandeja do sistema com as opções `Converter seleção` e `Sair`.
Se não conseguir detectar a seleção do Explorer, ele abre uma janela para escolher o arquivo manualmente.
O atalho padrão é `Ctrl+Alt+M`, deixando `Ctrl+Alt+P` livre para outro app.

Configuração padrão:

```json
{
  "hotkey": "ctrl+alt+m",
  "output_mode": "same_folder",
  "output_dir": "",
  "overwrite": false,
  "open_after_conversion": false,
  "ocr_language": "por+eng",
  "tesseract_cmd": "C:\\Program Files\\PDF24\\tesseract\\tesseract.exe",
  "tessdata_dir": "C:\\caminho\\para\\tessdata",
  "min_pdf_text_chars": 40,
  "pdf_render_dpi": 220
}
```

## Logs

Os logs ficam em:

```text
logs/app.log
```

## Empacotar em EXE

Execute:

```powershell
.\build_exe.bat
```

O executável será criado em:

```text
dist\MarkdownConverter.exe
```

## Menu de contexto do Windows

Para adicionar `Converter para Markdown` ao clique direito dos arquivos suportados:

```powershell
.\install_context_menu.bat
```

Para remover:

```powershell
.\uninstall_context_menu.bat
```

## Limitações da primeira versão

- OCR depende do Tesseract instalado no computador.
- PDFs em colunas podem ter texto extraído fora da ordem ideal.
- Tabelas complexas de Word podem ser simplificadas.
- Arquivos manuscritos ou imagens de baixa qualidade podem ter OCR impreciso.
- O atalho global pode depender de permissões do Windows e do foco do Explorer.

## Versão 2 (12/12/2026)

- **PDF escaneado:** OCR pelo [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF), que endireita e gira a página e usa todos os núcleos. Sem ele, o OCR interno também endireita a página e processa várias páginas em paralelo.
- **PDF digital:** [pymupdf4llm](https://github.com/pymupdf/pymupdf4llm), que mantém títulos, listas e **tabelas** em Markdown.
- **Idiomas:** usa a [tessdata_best](https://github.com/tesseract-ocr/tessdata_best) do sistema (`TESSDATA_PREFIX`). O `instalar_tesseract_ocr.bat` instala Tesseract, OCRmyPDF e os idiomas.
- **Word:** avisos de estilo do mammoth não vão mais para o Markdown.
- **Executável:** agora em pasta (`dist\MarkdownConverter.exe` + `dist\_internal`), sem descompactar a cada uso. O `build_exe.bat` atualiza o `dist` preservando o `config.json`.
- Novas opções no `config.json`: `deskew`, `use_ocrmypdf`, `ocr_workers` (0 = automático), `pdf_render_dpi` (300).

Teste com os mesmos arquivos (versão 1 × 2): PDF escaneado torto de 8 páginas, 314 × 674 palavras; PDF com tabela, texto solto × tabela Markdown.

## Licença

Código sob a [Licença MIT](LICENSE): qualquer pessoa pode usar, modificar e redistribuir, mantendo o aviso de autoria.

Bibliotecas de terceiros mantêm as próprias licenças. Atenção: o [PyMuPDF/pymupdf4llm](https://github.com/pymupdf/PyMuPDF) é AGPL-3.0. Quem **distribuir o .exe** (que embute o PyMuPDF) precisa seguir a AGPL, ou obter licença comercial da Artifex. Usar o programa no próprio computador não tem restrição.