#!/usr/bin/env bash
# Запуск в ~/pyatak
set -euo pipefail
[[ "$1" =~ ^[a-f0-9]{40}$ ]] || exit 2
test -s .env
deploy() {
  PYATAK_TAG="$1" docker compose -f production.yaml up -d --no-build --pull never --wait --wait-timeout 90
}
if deploy "$1"; then
  printf '%s\n' "$1" > current.sha
else
  if [[ -s current.sha ]]; then
    echo "Новая версия не подключена. Восстанавливаем предыдущую…"
    deploy "$(cat current.sha)"
  fi
  exit 1
fi
