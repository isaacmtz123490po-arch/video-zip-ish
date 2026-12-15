# Bot de descarga de video a ZIP para iSH

Instalación de una sola pegada (en iSH). Descarga el repositorio público, instala dependencias y ejecuta el bot:

```sh
set -e
apk update
apk add --no-cache curl tar
mkdir -p bot-video
cd bot-video
curl -fL https://github.com/isaacmtz123490po-arch/video-zip-ish/archive/refs/heads/main.tar.gz | tar -xz --strip-components=1
sh instalar_ish.sh
```

El instalador pide el token de BotFather (no se muestra al escribir) y el ID numérico de tu cuenta. Los guarda en `.env` local, con acceso restringido, y valida el token. No compartas ni publiques ese archivo. Deja iSH abierto mientras usas el bot.

Después, envía al bot que ya tienes un enlace a un video. Puedes añadir calidad máxima, por ejemplo `720`. El bot responde con un ZIP de menos de 50 MB y solo atiende al `OWNER_ID` configurado.

## Webhook/Vercel

Telegram solo puede entregar actualizaciones a un bot mediante webhook o long polling, no ambos. El instalador comprueba si el bot ya tiene webhook; si es así, explica que Vercel dejará de recibir mensajes y solo lo desconecta si escribes exactamente `CAMBIAR`. Si no quieres cambiar tu bot de Vercel, cancela y usa otro bot para iSH.

## Seguridad y límites

No admite DRM; descarga únicamente videos propios o que tengas permiso de guardar. Nunca subas `.env` a GitHub. La instalación deja el bot corriendo en primer plano; para pararlo usa Ctrl+C en iSH.
