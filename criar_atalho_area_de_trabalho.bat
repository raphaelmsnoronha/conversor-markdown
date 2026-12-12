@echo off
setlocal
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\MarkdownConverter.exe"
set "SHORTCUT=%USERPROFILE%\Desktop\Conversor Markdown.lnk"

if not exist "%EXE%" (
  echo Nao encontrei o executavel: %EXE%
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$wsh=New-Object -ComObject WScript.Shell; $s=$wsh.CreateShortcut('%SHORTCUT%'); $s.TargetPath='%EXE%'; $s.WorkingDirectory=(Split-Path -Parent '%EXE%'); $s.IconLocation='%EXE%,0'; $s.Description='Conversor universal para Markdown'; $s.Save()"
echo Atalho criado na area de trabalho.
endlocal
