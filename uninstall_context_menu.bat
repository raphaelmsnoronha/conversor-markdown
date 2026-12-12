@echo off
setlocal
chcp 65001 >nul
rem Remove a entrada atual (NoronhaMarkdown) e as dos nomes antigos (MDNoronha e MarkdownConverter).
for %%E in (.docx .doc .rtf .odt .pptx .epub .msg .eml .pdf .xlsx .xlsm .xltx .xltm .xls .csv .tsv .html .htm .xhtml .mhtml .mht .png .jpg .jpeg .webp .tif .tiff .bmp .gif) do (
  reg delete "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\NoronhaMarkdown" /f >nul 2>nul
  reg delete "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter" /f >nul 2>nul
  reg delete "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MDNoronha" /f >nul 2>nul
)
echo Menu de contexto removido.
endlocal
