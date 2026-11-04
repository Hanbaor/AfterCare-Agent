#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .runtime
mode=$1
shift
start() {
  local module=$1 port=$2 pidfile=".runtime/$1.pid"
  if [[ -s "$pidfile" ]] && valid "$module" "$(cat "$pidfile")"; then return; fi
  uv run --locked --no-sync python -c 'import sys;assert sys.platform=="linux"'
  nohup setsid .venv/bin/python -m uvicorn "aftercare.$module:app" --host 127.0.0.1 --port "$port" --no-access-log >>".runtime/$module.log" 2>&1 </dev/null &
  echo $! > "$pidfile"
}
valid() {
  [[ "$2" =~ ^[0-9]+$ ]] && [[ -r "/proc/$2/cmdline" ]] && tr '\0' ' ' <"/proc/$2/cmdline" | grep -Fq "uvicorn aftercare.$1:app"
}
case "$mode" in
start)
  start reference 18786
  start mcp_service 18781
  start worker 18782
  start web 8780
  ;;
stop)
  for mod in web worker mcp_service reference; do
    f=".runtime/$mod.pid"
    if [[ -s "$f" ]] && valid "$mod" "$(cat "$f")"; then kill "$(cat "$f")"; fi
  done
  ;;
*) exit 2;;
esac
