#!/bin/zsh
# Flight Lens用: 既存のBraveを終了して、リモートデバッグを有効にして起動します。
echo "Braveを終了して、リモートデバッグ有効で起動します。保存していない作業がないことを確認してください。"
read -r "REPLY?続行するにはEnter、キャンセルはCtrl+C: "
osascript -e 'tell application "Brave Browser" to quit' 2>/dev/null
sleep 1
exec /Applications/Brave\ Browser.app/Contents/MacOS/Brave\ Browser \
  --remote-debugging-port=9222
