#!/bin/bash
# restart the local dev server on :8090 (data in /tmp/gl-data)
cd "$(dirname "$0")"
[ -f /tmp/gl.pid ] && kill "$(cat /tmp/gl.pid)" 2>/dev/null; sleep 1
[ "$1" = "fresh" ] && rm -rf /tmp/gl-data
export ANTHROPIC_API_KEY=$(cat ~/.config/anthropic/api_key)
nohup .venv/bin/python server/app.py --port 8090 --data /tmp/gl-data --invite t1 > /tmp/gl.log 2>&1 &
echo $! > /tmp/gl.pid
