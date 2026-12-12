@echo off
setlocal
where tesseract >nul 2>nul
if %errorlevel% equ 0 (
  echo Tesseract ja esta instalado.
  exit /b 0
)

where winget >nul 2>nul
if %errorlevel% neq 0 (
  echo Winget nao encontrado. Instale manualmente o Tesseract OCR.
  echo Sugestao: https://github.com/tesseract-ocr/tesseract
  exit /b 1
)

winget install --id tesseract-ocr.tesseract --accept-source-agreements --accept-package-agreements
endlocal
