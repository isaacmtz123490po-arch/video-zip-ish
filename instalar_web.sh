#!/data/data/com.termux/files/usr/bin/sh
set -eu
printf '%s\n' '== Video ZIP Web local para Termux =='
pkg update -y
pkg install -y python python-pip ffmpeg
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
printf '\nAbre en el navegador de este teléfono: http://127.0.0.1:8765\n'
printf '%s\n' 'La interfaz funciona sin red después de guardarse; las descargas requieren internet y Termux abierto.'
exec .venv/bin/python web_app.py
