#!/bin/sh
set -eu

# Ejecutar desde la carpeta del proyecto en iSH.
printf '%s\n' '== Instalador Bot Video ZIP para iSH =='
apk update
apk add --no-cache python3 py3-pip py3-virtualenv ffmpeg

if [ ! -d .venv ]; then
  virtualenv .venv || {
    echo 'No se pudo crear el entorno virtual. Instala py3-virtualenv e inténtalo otra vez.' >&2
    exit 1
  }
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if [ ! -f .env ]; then
  printf '\nToken de BotFather (entrada oculta): '
  stty -echo 2>/dev/null || true
  IFS= read -r TELEGRAM_BOT_TOKEN
  stty echo 2>/dev/null || true
  printf '\nID numérico de tu cuenta Telegram: '
  IFS= read -r OWNER_ID
  case "$TELEGRAM_BOT_TOKEN" in *[!A-Za-z0-9:_-]*|'') echo 'Token vacío o con caracteres no válidos.' >&2; exit 1;; esac
  case "$OWNER_ID" in *[!0-9]*|'') echo 'El ID debe contener solo números.' >&2; exit 1;; esac
  umask 077
  printf 'TELEGRAM_BOT_TOKEN=%s\nOWNER_ID=%s\n' "$TELEGRAM_BOT_TOKEN" "$OWNER_ID" > .env
else
  echo 'Se usará la configuración existente en .env.'
fi

set -a
. ./.env
set +a

# Verifica que el token corresponda a un bot sin mostrarlo.
.venv/bin/python - <<'PY'
import os, requests, sys
try:
    r=requests.get('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/getMe',timeout=20)
    data=r.json()
except Exception as e:
    sys.exit('No pude contactar Telegram: '+type(e).__name__)
if not data.get('ok'):
    sys.exit('Telegram rechazó el token. Revisa el token en .env; no lo compartas.')
print('Token válido para @'+data['result'].get('username','bot'))
PY

WEBHOOK=$(.venv/bin/python - <<'PY'
import os,requests,sys
try:
 d=requests.get('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/getWebhookInfo',timeout=20).json()
 if not d.get('ok'): sys.exit(2)
 print(d['result'].get('url',''))
except Exception: sys.exit(2)
PY
) || { echo 'No se pudo consultar el webhook de Telegram.' >&2; exit 1; }
if [ -n "$WEBHOOK" ]; then
  printf '\nEste bot tiene webhook activo en: %s\n' "$WEBHOOK"
  printf '%s\n' 'iSH y ese webhook (por ejemplo Vercel) no pueden recibir mensajes al mismo tiempo.'
  printf '%s' '¿Lo desconecto para cambiar el bot a iSH? Vercel dejará de recibir mensajes. Escribe CAMBIAR para confirmar: '
  IFS= read -r CONFIRM
  if [ "$CONFIRM" != 'CAMBIAR' ]; then
    echo 'No cambié el webhook. El bot sigue como estaba; vuelve a ejecutar iniciar.sh si no hay webhook.'
    exit 0
  fi
  .venv/bin/python - <<'PY'
import os,requests,sys
try: d=requests.post('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/deleteWebhook',data={'drop_pending_updates':'true'},timeout=20).json()
except Exception: sys.exit('Falló la desconexión del webhook.')
if not d.get('ok'): sys.exit('Telegram no permitió desconectar el webhook.')
print('Webhook desconectado; el bot se ejecutará desde iSH.')
PY
fi

printf '\nInstalación lista. Iniciando el bot: déjalo abierto en iSH.\n'
exec .venv/bin/python bot_local.py
