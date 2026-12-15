# Bot de descarga de video a ZIP (iSH)

Bot personal de Telegram que recibe un enlace y responde con el video dentro de un ZIP. Solo atiende al ID configurado en `OWNER_ID`. No admite DRM: descarga únicamente contenido propio o que tengas permiso de guardar.

## Instalar en iSH (iPhone/iPad)

1. El repositorio actualmente es privado: asegúrate de que tu cuenta de GitHub tenga acceso. En iSH, instala Git y clona el repositorio; GitHub puede pedir usuario y un personal access token (no tu contraseña):

   ```sh
   apk add git
   git clone https://github.com/isaacmtz123490po-arch/video-zip-ish.git bot-video
   cd bot-video
   sh instalar_ish.sh
   ```

2. Crea el archivo local de configuración y edítalo:

   ```sh
   cp .env.example .env
   vi .env
   ```

   Completa `TELEGRAM_BOT_TOKEN` con el token del **bot que ya tienes** y `OWNER_ID` con tu ID numérico de Telegram. No compartas ni subas `.env`.

3. Inicia el bot:

   ```sh
   sh iniciar.sh
   ```

   En el chat con tu bot, envíale una URL; puedes añadir una calidad máxima, por ejemplo `720`.

## Importante: bot existente y webhook

Telegram no permite usar `getUpdates` (long polling en iSH) al mismo tiempo que un webhook. Al iniciar, el programa detecta si hay uno activo y se detiene sin modificarlo. Si el bot ya está conectado a Vercel mediante webhook, no lo quites si quieres que Vercel siga funcionando. Para probar en iSH sin tocar el despliegue, crea un segundo bot con BotFather; o decide cambiarlo a iSH y quitar el webhook manualmente con `python3 bot_local.py --quitar-webhook`.

## Dependencias y archivos

`instalar_ish.sh` instala Python, pip, FFmpeg y las dependencias Python. `video_zip.py` también se puede ejecutar directamente para descargar y empaquetar sin Telegram.

El ZIP enviado por Telegram debe quedar por debajo del límite de 50 MB del Bot API; el bot prueba calidades inferiores si hace falta.
