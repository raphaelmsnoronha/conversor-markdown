@echo off
setlocal
rem Instala o que o Noronha Markdown usa para OCR de qualidade:
rem Tesseract, Ghostscript, OCRmyPDF, pymupdf4llm e os idiomas tessdata_best (por, eng, osd).

where winget >nul 2>nul
if %errorlevel% neq 0 (
  echo Winget nao encontrado. Instale manualmente: https://github.com/tesseract-ocr/tesseract
  exit /b 1
)

where tesseract >nul 2>nul || winget install --id tesseract-ocr.tesseract -e --accept-source-agreements --accept-package-agreements
where gswin64c >nul 2>nul || winget install --id ArtifexSoftware.GhostScript -e --accept-source-agreements --accept-package-agreements
python -m pip install --upgrade ocrmypdf pymupdf4llm

if defined TESSDATA_PREFIX (
  set "TD=%TESSDATA_PREFIX%"
) else (
  set "TD=%LOCALAPPDATA%\tessdata-best"
)
if not exist "%TD%" mkdir "%TD%"
for %%L in (por eng osd) do (
  if not exist "%TD%\%%L.traineddata" curl -fL -o "%TD%\%%L.traineddata" "https://github.com/tesseract-ocr/tessdata_best/raw/main/%%L.traineddata"
)
if not defined TESSDATA_PREFIX setx TESSDATA_PREFIX "%TD%" >nul

echo.
echo Pronto. Feche e abra o Noronha Markdown para usar o OCR novo.
endlocal
