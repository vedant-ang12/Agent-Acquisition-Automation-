#!/usr/bin/env sh
cd "$(dirname "$0")" || exit 1
python3 -m pip install -q -r requirements.txt
python3 -m playwright install chromium
( sleep 2; (xdg-open http://127.0.0.1:8000 || open http://127.0.0.1:8000) >/dev/null 2>&1 ) &
export PORT=8000
python3 -m app.server
