#!/bin/sh
set -eu
if [ ! -f .env ]; then
  echo 'Falta .env. Copia .env.example a .env y configura token e ID.' >&2
  exit 1
fi
set -a
. ./.env
set +a
exec .venv/bin/python bot_local.py "$@"
