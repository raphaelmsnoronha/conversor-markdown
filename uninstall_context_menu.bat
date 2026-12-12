@echo off
setlocal
for %%E in (.docx .pdf .xlsx .xlsm .xltx .xltm .xls .csv .tsv .html .htm .xhtml .mhtml .mht .png .jpg .jpeg .webp .tif .tiff .bmp .gif) do (
  reg delete "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter" /f >nul 2>nul
)
echo Menu de contexto removido.
endlocal
