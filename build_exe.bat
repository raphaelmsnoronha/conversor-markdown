@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%LocalAppData%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"

"%PYTHON_EXE%" -m PyInstaller --noconfirm --noconsole --onedir --name MarkdownConverter --icon "resources\icon.ico" --add-data "config.json;." --add-data "resources\icon.ico;resources" --collect-data tkinterdnd2 --collect-all pymupdf4llm --collect-all pymupdf --collect-all pymupdf_layout --exclude-module torch --exclude-module torchvision --exclude-module transformers --exclude-module scipy --exclude-module sympy --exclude-module pandas --exclude-module huggingface_hub --exclude-module docling --exclude-module docling_core --exclude-module docling_parse --exclude-module easyocr --exclude-module rapidocr --collect-all onnxruntime --exclude-module matplotlib --exclude-module IPython app.py
echo.
echo EXE gerado em: %CD%\dist\MarkdownConverter\MarkdownConverter.exe
endlocal
