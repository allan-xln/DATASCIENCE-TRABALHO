#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/uvicorn ]]; then
  echo "Ambiente não instalado. Execute ./setup.sh primeiro." >&2
  exit 1
fi
if [[ ! -f data/database/qualidade_agua.db ]]; then
  echo "Dados não preparados. Execute ./run_pipeline.sh primeiro." >&2
  exit 1
fi

API_PORT="${API_PORT:-8010}"
FRONT_PORT="${FRONT_PORT:-5174}"
API_PID_FILE=".api_${API_PORT}.pid"
FRONT_PID_FILE=".frontend_${FRONT_PORT}.pid"
RUN_APP_PID_FILE=".run_app_${API_PORT}_${FRONT_PORT}.pid"

port_open() {
  .venv/bin/python - "$1" <<'PY'
import socket
import sys

with socket.socket() as sock:
    sock.settimeout(0.4)
    sys.exit(0 if sock.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 1)
PY
}

if port_open "$API_PORT"; then
  if curl -fsS "http://localhost:${API_PORT}/api/health" >/dev/null 2>&1 &&
     curl -fsS "http://localhost:${FRONT_PORT}" >/dev/null 2>&1; then
    echo "O projeto já está rodando:"
    echo "  Dashboard: http://localhost:${FRONT_PORT}"
    echo "  API Docs:  http://localhost:${API_PORT}/docs"
    echo "Para reiniciar, rode ./stop_app.sh e depois ./run_app.sh."
    exit 0
  fi
  echo "A porta ${API_PORT} já está em uso por outro processo." >&2
  echo "Tente ./stop_app.sh ou rode com outra porta: API_PORT=8011 FRONT_PORT=5175 ./run_app.sh" >&2
  exit 1
fi
if port_open "$FRONT_PORT"; then
  echo "A porta ${FRONT_PORT} já está em uso por outro processo." >&2
  echo "Tente ./stop_app.sh ou rode com outra porta: API_PORT=8011 FRONT_PORT=5175 ./run_app.sh" >&2
  exit 1
fi

if [[ -x .tools/node/bin/npm && -x .tools/node/bin/node ]]; then
  NODE_BIN="$ROOT/.tools/node/bin"
elif command -v npm >/dev/null 2>&1 && command -v node >/dev/null 2>&1; then
  NODE_BIN="$(dirname "$(command -v npm)")"
else
  echo "Node não instalado. Execute ./setup.sh primeiro." >&2
  exit 1
fi

cleanup() {
  kill "${API_PID:-}" "${FRONT_PID:-}" 2>/dev/null || true
  rm -f "$API_PID_FILE" "$FRONT_PID_FILE" "$RUN_APP_PID_FILE"
}
trap cleanup EXIT INT TERM
echo "$$" > "$RUN_APP_PID_FILE"

echo "[app] Iniciando API em http://localhost:${API_PORT}/docs"
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port "$API_PORT" > .api.log 2>&1 &
API_PID=$!
echo "$API_PID" > "$API_PID_FILE"

echo "[app] Iniciando dashboard em http://localhost:${FRONT_PORT}"
PATH="$NODE_BIN:$PATH" VITE_API_URL="http://localhost:${API_PORT}" \
  npm --prefix frontend run dev -- --host 0.0.0.0 --port "$FRONT_PORT" > .frontend.log 2>&1 &
FRONT_PID=$!
echo "$FRONT_PID" > "$FRONT_PID_FILE"

for _ in {1..30}; do
  if curl -fsS "http://localhost:${API_PORT}/api/health" >/dev/null &&
     curl -fsS "http://localhost:${FRONT_PORT}" >/dev/null; then
    echo
    echo "Data Science - Trabalho pronto:"
    echo "  Dashboard: http://localhost:${FRONT_PORT}"
    echo "  API Docs:  http://localhost:${API_PORT}/docs"
    echo "  Para encerrar: Ctrl+C"
    wait
  fi
  sleep 1
done

echo "Falha ao iniciar. Consulte .api.log e .frontend.log." >&2
exit 1
