# Bot de descarga de video a ZIP para Termux

## Instalación de una sola pegada

Abre Termux en Android y pega el bloque completo:

```sh
set -e
pkg update -y
pkg install -y curl tar
mkdir -p bot-video
cd bot-video
curl -fL https://github.com/isaacmtz123490po-arch/video-zip-ish/archive/refs/heads/main.tar.gz | tar -xz --strip-components=1
sh instalar_termux.sh
```

El instalador instala Python y FFmpeg, prepara dependencias, pide el token de BotFather (no se muestra al escribir) y tu ID numérico de Telegram, valida el token y arranca el bot. Las credenciales se guardan solo en `.env` dentro del teléfono; nunca compartas ese archivo ni lo subas a GitHub.

Cuando esté funcionando, envía al bot un enlace de video; puedes añadir una calidad máxima, por ejemplo `720`. El bot devuelve el video en un ZIP de hasta 50 MB. Atiende solo a `OWNER_ID`. Mantén Termux abierto mientras lo usas; puedes detenerlo con Ctrl+C.

## Si el bot ya usa Vercel

Telegram solo puede entregar actualizaciones mediante webhook o long polling, no los dos a la vez. El instalador detecta un webhook y no lo desconecta a menos que escribas exactamente `CAMBIAR`. Si quieres conservar Vercel, cancela y usa otro bot para Termux.

## Uso en computadora sin Telegram

`python video_zip.py` descarga y empaqueta localmente. Descarga solo contenido propio o que tengas permiso de guardar; no admite DRM.
