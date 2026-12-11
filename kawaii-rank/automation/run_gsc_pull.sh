#!/bin/bash
# 毎日の自動実行から呼ばれる（Mac）。サーチコンソールのデータを取得するだけ。
cd "$(dirname "$0")/.."
mkdir -p logs
.venv/bin/python scripts/gsc_pull.py >> logs/gsc_pull_auto.log 2>&1
