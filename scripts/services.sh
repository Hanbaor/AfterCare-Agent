#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .runtime
mode=$1
shift
start() {
  local module=$1 port=$2 pidfile=".runtime/$1.pid"
  if [[ -s "$pidfile" ]] && valid "$module" "$(cat "$pidfile")"; then return; fi
  AFTERCARE_ROLE="$module" nohup setsid uv run --locked python -c 'import os,sys;from pathlib import Path;Path(sys.argv[1]).write_text(str(os.getpid()));os.execv(sys.executable,[sys.executable,"-m","uvicorn",*sys.argv[2:]])' "$pidfile" "aftercare.$module:app" --host 127.0.0.1 --port "$port" --timeout-graceful-shutdown 3 --no-access-log >>".runtime/$module.log" 2>&1 </dev/null &
  local launcher=$!
  for _ in {1..200}; do
    if [[ -s "$pidfile" ]] && valid "$module" "$(cat "$pidfile")"; then return; fi
    if ! ps -p "$launcher" >/dev/null; then return 1; fi
    sleep .1
  done
  return 1
}
valid() {
  [[ "$2" =~ ^[0-9]+$ ]] && [[ -r "/proc/$2/cmdline" ]] && [[ "/proc/$2/cwd" -ef "$PWD" ]] && tr '\0' ' ' <"/proc/$2/cmdline" | grep -Fq "uvicorn aftercare.$1:app"
}
case "$mode" in
start|start-tools)
  start reference 18786
  start mcp_service 18781
  if [[ "$mode" == start ]]; then start worker 18782; fi
  start web 8780
  if [[ "$mode" == start ]]; then
    uv run --locked python scripts/service-check.py ready
  else
    uv run --locked python scripts/service-check.py ready web reference mcp_service
  fi
  ;;
stop)
  for mod in web worker mcp_service reference; do
    f=".runtime/$mod.pid"
    if [[ -s "$f" ]] && valid "$mod" "$(cat "$f")"; then kill "$(cat "$f")"; fi
  done
  uv run --locked python scripts/service-check.py stopped
  ;;
*) exit 2;;
esac
