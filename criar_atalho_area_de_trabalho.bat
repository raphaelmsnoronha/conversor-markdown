@echo off
setlocal
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\MDNoronha.exe"

if not exist "%EXE%" (
  echo Não encontrei o executável: "%EXE%"
  echo Rode o build_exe.bat primeiro.
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $desktop=[Environment]::GetFolderPath('Desktop'); $exe=$env:EXE; $link=Join-Path $desktop 'MD Noronha.lnk'; $oldLink=Join-Path $desktop 'Conversor Markdown.lnk'; $wsh=New-Object -ComObject WScript.Shell; $s=$wsh.CreateShortcut($link); $s.TargetPath=$exe; $s.WorkingDirectory=[IO.Path]::GetDirectoryName($exe); $s.IconLocation=$exe+',0'; $s.Description='MD Noronha: converte documentos para Markdown'; $s.Save(); if (Test-Path -LiteralPath $oldLink) { Remove-Item -LiteralPath $oldLink }"
if errorlevel 1 exit /b 1
echo Atalho "MD Noronha" criado na área de trabalho.
endlocal
