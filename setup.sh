#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "[setup] Preparando Python..."
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

if [[ -x .tools/node/bin/node && -x .tools/node/bin/npm ]]; then
  NODE_BIN="$ROOT/.tools/node/bin"
elif command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
  NODE_BIN="$(dirname "$(command -v node)")"
else
  echo "[setup] Node não encontrado; instalando versão portátil em .tools/..."
  mkdir -p .tools
  OS="$(uname -s)"
  ARCH="$(uname -m)"
  case "${OS}-${ARCH}" in
    Linux-x86_64) PLATFORM="linux-x64" ;;
    Linux-aarch64|Linux-arm64) PLATFORM="linux-arm64" ;;
    Darwin-x86_64) PLATFORM="darwin-x64" ;;
    Darwin-arm64) PLATFORM="darwin-arm64" ;;
    *)
      echo "Sistema não suportado para Node portátil: ${OS}-${ARCH}. Instale Node.js manualmente e rode ./setup.sh de novo." >&2
      exit 1
      ;;
  esac
  VERSION="$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | sed -n "s/.*node-\\(v[^-]*\\)-${PLATFORM}.tar.xz/\\1/p" | head -n1)"
  ARCHIVE="node-${VERSION}-${PLATFORM}.tar.xz"
  curl -fL "https://nodejs.org/dist/${VERSION}/${ARCHIVE}" -o ".tools/${ARCHIVE}"
  rm -rf .tools/node
  tar -xJf ".tools/${ARCHIVE}" -C .tools
  mv ".tools/node-${VERSION}-${PLATFORM}" .tools/node
  rm ".tools/${ARCHIVE}"
  NODE_BIN="$ROOT/.tools/node/bin"
fi

echo "[setup] Instalando dependências React..."
PATH="$NODE_BIN:$PATH" npm --prefix frontend install
echo "[setup] Validando build do frontend..."
PATH="$NODE_BIN:$PATH" npm --prefix frontend run build

echo
echo "[setup] Tudo instalado. Próximos comandos:"
echo "  ./run_pipeline.sh"
echo "  ./run_app.sh"
