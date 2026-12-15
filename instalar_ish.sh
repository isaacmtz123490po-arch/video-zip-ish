#!/bin/sh
set -eu
apk update
apk add python3 py3-pip ffmpeg
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
printf '\nInstalado. Configura TELEGRAM_BOT_TOKEN y OWNER_ID en el entorno antes de iniciar.\n'
