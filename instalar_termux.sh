#!/data/data/com.termux/files/usr/bin/sh
set -eu

printf '%s\n' '== Bot Video ZIP para Termux (Android) =='
pkg update -y
pkg install -y python git ffmpeg

if [ ! -d .venv ]; then
  python -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if [ ! -f .env ]; then
  printf '\nToken de BotFather (no se mostrará al escribir): '
  stty -echo 2>/dev/null || true
  IFS= read -r TELEGRAM_BOT_TOKEN
  stty echo 2>/dev/null || true
  printf '\nID numérico de tu cuenta Telegram: '
  IFS= read -r OWNER_ID
  case "$TELEGRAM_BOT_TOKEN" in *[!A-Za-z0-9:_-]*|'') echo 'Token vacío o no válido.' >&2; exit 1;; esac
  case "$OWNER_ID" in *[!0-9]*|'') echo 'El ID debe contener solo números.' >&2; exit 1;; esac
  umask 077
  printf 'TELEGRAM_BOT_TOKEN=%s\nOWNER_ID=%s\n' "$TELEGRAM_BOT_TOKEN" "$OWNER_ID" > .env
else
  echo 'Usaré las credenciales locales de .env.'
fi

set -a
. ./.env
set +a

.venv/bin/python - <<'PY'
import os, requests, sys
try:
    d=requests.get('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/getMe',timeout=20).json()
except Exception as e:
    sys.exit('No pude contactar Telegram: '+type(e).__name__)
if not d.get('ok'): sys.exit('Telegram rechazó el token; revisa .env.')
print('Token verificado para @'+d['result'].get('username','bot'))
PY

WEBHOOK=$(.venv/bin/python - <<'PY'
import os,requests,sys
try:
 d=requests.get('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/getWebhookInfo',timeout=20).json()
 if not d.get('ok'): sys.exit(2)
 print(d['result'].get('url',''))
except Exception: sys.exit(2)
PY
) || { echo 'No pude consultar el webhook de Telegram.' >&2; exit 1; }
if [ -n "$WEBHOOK" ]; then
  printf '\nEste bot tiene webhook activo: %s\n' "$WEBHOOK"
  echo 'Termux y el webhook (por ejemplo Vercel) no pueden recibir actualizaciones a la vez.'
  printf '%s' '¿Quito el webhook? Vercel dejará de recibir mensajes. Escribe CAMBIAR para confirmar: '
  IFS= read -r CONFIRM
  if [ "$CONFIRM" != 'CAMBIAR' ]; then
    echo 'No hice cambios al webhook. Para conservar Vercel, usa otro bot en Termux.'
    exit 0
  fi
  .venv/bin/python - <<'PY'
import os,requests,sys
try: d=requests.post('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/deleteWebhook',data={'drop_pending_updates':'true'},timeout=20).json()
except Exception: sys.exit('Falló la desconexión del webhook.')
if not d.get('ok'): sys.exit('Telegram no permitió quitar el webhook.')
print('Webhook quitado. El bot seguirá desde Termux.')
PY
fi

printf '\nInstalación lista. Iniciando; mantén Termux abierto.\n'
exec .venv/bin/python bot_local.py
