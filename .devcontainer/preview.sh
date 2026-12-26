#!/usr/bin/env bash
set -eu
if curl -fsS http://127.0.0.1:5077/healthz >/dev/null 2>&1; then exit 0; fi
nohup python -m flask --app app run --host 0.0.0.0 --port 5077 --reload --no-debugger > /tmp/sport-preview.log 2>&1 </dev/null &
for attempt in {1..30}; do
  if curl -fsS http://127.0.0.1:5077/healthz >/dev/null 2>&1; then exit 0; fi
  sleep 1
done
tail -30 /tmp/sport-preview.log
exit 1
