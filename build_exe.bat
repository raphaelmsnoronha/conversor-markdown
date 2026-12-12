@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%LocalAppData%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

"%PYTHON_EXE%" -m PyInstaller --noconfirm --noconsole --onedir --distpath "build\out" --name MarkdownConverter --icon "resources\icon.ico" --add-data "config.json;." --add-data "resources\icon.ico;resources" --collect-data tkinterdnd2 --collect-all pymupdf4llm --collect-all pymupdf --collect-all pymupdf_layout --exclude-module torch --exclude-module torchvision --exclude-module transformers --exclude-module scipy --exclude-module sympy --exclude-module pandas --exclude-module huggingface_hub --exclude-module docling --exclude-module docling_core --exclude-module docling_parse --exclude-module easyocr --exclude-module rapidocr --collect-all onnxruntime --collect-all markitdown --collect-all magika --hidden-import pptx --hidden-import olefile --exclude-module matplotlib --exclude-module IPython app.py
if errorlevel 1 exit /b 1
rem Copia para dist\ mantendo o caminho de sempre (atalho, Ctrl+Alt+M e menu do botao direito)
rem e preservando o config.json do usuario.
robocopy "build\out\MarkdownConverter" "dist" /E /XF config.json /NFL /NDL /NJH /NJS >nul
echo.
echo EXE atualizado em: %CD%\dist\MarkdownConverter.exe
endlocal
