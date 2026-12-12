@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHON_EXE=%LocalAppData%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

"%PYTHON_EXE%" -m PyInstaller --noconfirm --noconsole --onedir --distpath "build\out" --name MDNoronha --icon "resources\icon.ico" --add-data "config.json;." --add-data "resources\icon.ico;resources" --collect-data tkinterdnd2 --collect-data sv_ttk --collect-all pymupdf4llm --collect-all pymupdf --collect-all pymupdf_layout --exclude-module torch --exclude-module torchvision --exclude-module transformers --exclude-module scipy --exclude-module sympy --exclude-module pandas --exclude-module huggingface_hub --exclude-module docling --exclude-module docling_core --exclude-module docling_parse --exclude-module easyocr --exclude-module rapidocr --collect-all onnxruntime --collect-all markitdown --collect-all magika --hidden-import pptx --hidden-import olefile --hidden-import sv_ttk --hidden-import plyer.platforms.win.notification --exclude-module matplotlib --exclude-module IPython app.py
if errorlevel 1 exit /b 1
rem Copia para dist\ mantendo o caminho de sempre (atalho, Ctrl+Alt+M e menu do botão direito)
rem e preservando o config.json do usuário.
robocopy "build\out\MDNoronha" "dist" /E /XF config.json /NFL /NDL /NJH /NJS >nul
if not exist "dist\config.json" copy /y "config.json" "dist\config.json" >nul
echo.
echo EXE atualizado em: %CD%\dist\MDNoronha.exe
if exist "dist\MarkdownConverter.exe" (
  echo.
  echo ATENÇÃO: o executável antigo dist\MarkdownConverter.exe ainda existe.
  echo Rode install_context_menu.bat e criar_atalho_area_de_trabalho.bat para apontar
  echo tudo para o MDNoronha.exe e depois apague o executável antigo.
)
endlocal
