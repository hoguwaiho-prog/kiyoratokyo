#!/bin/bash
# Mac：毎日 9:17 に /gsc-pull と同じ処理を自動で動かす（launchd に登録）。
# スリープ中で時刻を過ぎた場合は、次に起きたときに実行されます。
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
LABEL=com.kawaii.gscpull
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
chmod +x "$DIR/automation/run_gsc_pull.sh"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$DIR/automation/run_gsc_pull.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>9</integer><key>Minute</key><integer>17</integer></dict>
  <key>StandardOutPath</key><string>$DIR/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$DIR/logs/launchd.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "登録しました。毎日 9:17 に自動で取得します。"
echo "今すぐ試すには： launchctl kickstart gui/$(id -u)/$LABEL"
echo "やめるには：     launchctl bootout gui/$(id -u)/$LABEL && rm \"$PLIST\""
