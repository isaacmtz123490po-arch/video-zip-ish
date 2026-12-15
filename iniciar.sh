#!/bin/sh
set -eu
if [ ! -f .env ]; then
  echo 'Primero ejecuta: sh instalar_ish.sh' >&2
  exit 1
fi
set -a
. ./.env
set +a
exec .venv/bin/python bot_local.py "$@"
