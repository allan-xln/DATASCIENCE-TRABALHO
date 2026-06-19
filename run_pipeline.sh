#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  echo "Ambiente não instalado. Execute ./setup.sh primeiro." >&2
  exit 1
fi

.venv/bin/python pipeline.py "$@"
