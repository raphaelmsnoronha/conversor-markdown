@echo off
setlocal
chcp 65001 >nul
set "APP_DIR=%~dp0"
set "EXE=%APP_DIR%dist\NoronhaMarkdown.exe"

if not exist "%EXE%" (
  echo Não encontrei o executável: "%EXE%"
  echo Rode o build_exe.bat primeiro.
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $desktop=[Environment]::GetFolderPath('Desktop'); $exe=$env:EXE; $link=Join-Path $desktop 'Noronha Markdown.lnk'; $oldLink=Join-Path $desktop 'Conversor Markdown.lnk'; $wsh=New-Object -ComObject WScript.Shell; $s=$wsh.CreateShortcut($link); $s.TargetPath=$exe; $s.WorkingDirectory=[IO.Path]::GetDirectoryName($exe); $s.IconLocation=$exe+',0'; $s.Description='Noronha Markdown: converte documentos para Markdown'; $s.Save(); foreach ($old in @($oldLink, (Join-Path $desktop 'MD Noronha.lnk'))) { if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old } }"
if errorlevel 1 exit /b 1
echo Atalho "Noronha Markdown" criado na área de trabalho.
endlocal
