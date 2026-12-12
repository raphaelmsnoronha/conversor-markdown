@echo off
setlocal
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\MarkdownConverter.exe"

if not exist "%EXE%" (
  echo Nao encontrei o executavel: %EXE%
  exit /b 1
)

for %%E in (.docx .doc .rtf .odt .pptx .epub .msg .eml .pdf .xlsx .xlsm .xltx .xltm .xls .csv .tsv .html .htm .xhtml .mhtml .mht .png .jpg .jpeg .webp .tif .tiff .bmp .gif) do (
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter" /ve /d "Converter para Markdown" /f >nul
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter" /v "Icon" /d "%EXE%" /f >nul
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter\command" /ve /d "\"%EXE%\" \"%%1\"" /f >nul
)

echo Menu de contexto instalado.
endlocal
