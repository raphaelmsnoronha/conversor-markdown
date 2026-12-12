@echo off
setlocal
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\MDNoronha.exe"
set "SHORTCUT=%USERPROFILE%\Desktop\MD Noronha.lnk"
set "OLD_SHORTCUT=%USERPROFILE%\Desktop\Conversor Markdown.lnk"

if not exist "%EXE%" (
  echo Não encontrei o executável: %EXE%
  echo Rode o build_exe.bat primeiro.
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$wsh=New-Object -ComObject WScript.Shell; $s=$wsh.CreateShortcut('%SHORTCUT%'); $s.TargetPath='%EXE%'; $s.WorkingDirectory=(Split-Path -Parent '%EXE%'); $s.IconLocation='%EXE%,0'; $s.Description='MD Noronha: converte documentos para Markdown'; $s.Save()"
if errorlevel 1 exit /b 1
rem O atalho antigo apontava para o MarkdownConverter.exe.
if exist "%OLD_SHORTCUT%" del "%OLD_SHORTCUT%"
echo Atalho "MD Noronha" criado na área de trabalho.
endlocal
