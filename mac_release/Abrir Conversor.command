#!/bin/bash
set -eu
cd "$(dirname "$0")"
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13
if ! "$PY" -c 'import tkinter' 2>/dev/null; then
  /usr/bin/osascript -e 'display alert "Instale o Python 3.13 para macOS" message "Use o instalador universal2 de python.org. Depois abra o Conversor novamente."'
  exit 1
fi
ENV="$HOME/Library/Application Support/Conversor Markdown/venv-3.13"
if [ ! -x "$ENV/bin/python" ]; then "$PY" -m venv "$ENV"; fi
if ! cmp -s requirements.txt "$ENV/requirements.installed"; then
  "$ENV/bin/python" -m pip install --only-binary=:all: -r requirements.txt || "$ENV/bin/python" -m pip install -r requirements.txt
  cp requirements.txt "$ENV/requirements.installed"
fi
exec "$ENV/bin/python" main.py
