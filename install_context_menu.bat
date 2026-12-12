@echo off
setlocal
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\MDNoronha.exe"

if not exist "%EXE%" (
  echo Não encontrei o executável: %EXE%
  echo Rode o build_exe.bat primeiro.
  exit /b 1
)

for %%E in (.docx .doc .rtf .odt .pptx .epub .msg .eml .pdf .xlsx .xlsm .xltx .xltm .xls .csv .tsv .html .htm .xhtml .mhtml .mht .png .jpg .jpeg .webp .tif .tiff .bmp .gif) do (
  rem Remove a entrada do nome antigo (Conversor Markdown) para não ficarem duas no menu.
  reg delete "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MarkdownConverter" /f >nul 2>nul
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MDNoronha" /ve /d "Converter com MD Noronha" /f >nul
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MDNoronha" /v "Icon" /d "%EXE%" /f >nul
  reg add "HKCU\Software\Classes\SystemFileAssociations\%%E\shell\MDNoronha\command" /ve /d "\"%EXE%\" \"%%1\"" /f >nul
)

echo Menu de contexto instalado: "Converter com MD Noronha".
endlocal
