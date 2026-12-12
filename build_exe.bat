@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHON_EXE=%LocalAppData%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

set "OCR_DATA=resources\tessdata"
if defined TESSDATA_PREFIX if exist "%TESSDATA_PREFIX%\por.traineddata" if exist "%TESSDATA_PREFIX%\eng.traineddata" set "OCR_DATA=%TESSDATA_PREFIX%"
for %%L in (por eng) do (
  if not exist "%OCR_DATA%\%%L.traineddata" (
    echo Idioma de OCR ausente: "%OCR_DATA%\%%L.traineddata"
    echo Coloque por.traineddata e eng.traineddata em TESSDATA_PREFIX ou resources\tessdata.
    exit /b 1
  )
)

"%PYTHON_EXE%" -m PyInstaller --noconfirm --noconsole --onedir --distpath "build\out" --name NoronhaMarkdown --icon "resources\icon.ico" --add-data "config.json;." --add-data "resources\icon.ico;resources" --add-data "%OCR_DATA%\por.traineddata;resources\tessdata" --add-data "%OCR_DATA%\eng.traineddata;resources\tessdata" --collect-data tkinterdnd2 --collect-data sv_ttk --collect-all pymupdf4llm --collect-all pymupdf --collect-all pymupdf_layout --exclude-module torch --exclude-module torchvision --exclude-module transformers --exclude-module scipy --exclude-module sympy --exclude-module pandas --exclude-module huggingface_hub --exclude-module docling --exclude-module docling_core --exclude-module docling_parse --exclude-module easyocr --exclude-module rapidocr --collect-all onnxruntime --collect-all markitdown --collect-all magika --hidden-import pptx --hidden-import olefile --hidden-import sv_ttk --hidden-import plyer.platforms.win.notification --exclude-module matplotlib --exclude-module IPython app.py
if errorlevel 1 exit /b 1
rem Copia para dist\ mantendo o caminho de sempre (atalho, Ctrl+Alt+M e menu do botão direito)
rem e preservando o config.json do usuário.
robocopy "build\out\NoronhaMarkdown" "dist" /E /XF config.json /NFL /NDL /NJH /NJS >nul
if errorlevel 8 (
  echo Falha ao copiar o pacote para dist.
  exit /b 1
)
if not exist "dist\config.json" (
  copy /y "config.json" "dist\config.json" >nul
  if errorlevel 1 (
    echo Falha ao copiar config.json para dist.
    exit /b 1
  )
)
for %%L in (por eng) do (
  if not exist "dist\_internal\resources\tessdata\%%L.traineddata" (
    echo O pacote está sem o idioma de OCR %%L.
    exit /b 1
  )
)
echo.
echo EXE atualizado em: "%CD%\dist\NoronhaMarkdown.exe"
if exist "dist\MDNoronha.exe" del /q "dist\MDNoronha.exe"
if exist "dist\MarkdownConverter.exe" (
  echo.
  echo ATENÇÃO: o executável antigo dist\MarkdownConverter.exe ainda existe.
  echo Rode install_context_menu.bat e criar_atalho_area_de_trabalho.bat para apontar
  echo tudo para o NoronhaMarkdown.exe e depois apague o executável antigo.
)
endlocal
