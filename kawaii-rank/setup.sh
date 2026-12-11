#!/bin/bash
# Mac用：Pythonの環境（.venv）を作り、必要な部品を入れる。何回実行しても大丈夫。
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 がありません。https://www.python.org からインストールしてください。"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt
[ -f .env ] || cp .env.example .env
chmod 600 .env
chmod 700 secrets
echo "準備ができました（.venv と .env を作成）。"
