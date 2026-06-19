#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

FOUND=0

stop_pid_file() {
  local file="$1"
  local pid

  [[ -f "$file" ]] || return 0
  pid="$(cat "$file" 2>/dev/null || true)"

  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    FOUND=1
    echo "[stop] Encerrando processo $pid registrado em $file"
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true
  fi

  rm -f "$file"
}

for file in .api_*.pid .frontend_*.pid .run_app_*.pid .api.pid .frontend.pid .run_app.pid; do
  stop_pid_file "$file"
done

sleep 1

for file in .api_*.pid .frontend_*.pid .run_app_*.pid .api.pid .frontend.pid .run_app.pid; do
  stop_pid_file "$file"
done

if [[ "$FOUND" -eq 0 ]]; then
  echo "[stop] Nenhum processo do projeto registrado para encerrar."
else
  echo "[stop] Projeto encerrado."
fi
