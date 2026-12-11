@echo off
chcp 65001 >nul
rem Windows用：Pythonの環境（.venv）を作り、必要な部品を入れる。何回実行しても大丈夫。
cd /d "%~dp0"
where py >nul 2>nul || (echo Python がありません。https://www.python.org からインストールしてください。 & exit /b 1)
if not exist .venv py -3 -m venv .venv
.venv\Scripts\python -m pip install --quiet --upgrade pip
.venv\Scripts\python -m pip install --quiet -r requirements.txt
if not exist .env copy .env.example .env >nul
echo 準備ができました（.venv と .env を作成）。
