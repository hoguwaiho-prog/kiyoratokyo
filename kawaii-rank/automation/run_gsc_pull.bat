@echo off
chcp 65001 >nul
rem 毎日の自動実行から呼ばれる（Windows）。サーチコンソールのデータを取得するだけ。
cd /d "%~dp0.."
if not exist logs mkdir logs
.venv\Scripts\python scripts\gsc_pull.py >> logs\gsc_pull_auto.log 2>&1
