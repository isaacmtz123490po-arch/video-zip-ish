# Video ZIP Web local para Termux (Android)

Una interfaz web ligera servida desde Termux en el mismo Android. No necesitas crear APK ni dejar el token del bot dentro de una web. La interfaz se puede guardar en caché y abrir sin conexión; las descargas sí requieren internet y que Termux esté ejecutando el servidor.

## Instalar y arrancar de una pegada

En Termux pega el bloque completo:

```sh
set -e
pkg update -y
pkg install -y curl tar
mkdir -p video-zip-termux
cd video-zip-termux
curl -fL https://github.com/isaacmtz123490po-arch/video-zip-termux/archive/refs/heads/main.tar.gz | tar -xz --strip-components=1
sh instalar_web.sh
```

Cuando Termux muestre `Interfaz lista`, abre Chrome (o el navegador de Android) en:

    http://127.0.0.1:8765

La primera vez abre la página mientras Termux sirve la interfaz, para que el navegador guarde los archivos del sitio. Puedes usar «Instalar app» si el navegador lo ofrece o «Añadir a pantalla de inicio». La interfaz puede mostrarse después sin conexión; los videos no se descargan sin internet. No cierres Termux ni deslices fuera su proceso durante una descarga.

La app procesa enlaces en el propio teléfono y limita la descarga a 49 MB para evitar usar demasiada memoria/espacio en Termux. No admite DRM. Descarga solo videos propios o autorizados.

## Bot existente

Esta página local no requiere el bot ni su token: descarga directamente desde Termux. El bot de Telegram puede mantenerse aparte. Si además quieres ejecutar `bot_local.py`, Telegram solo permite webhook o long polling para el mismo bot, no ambos a la vez.

## Bot de Telegram opcional

Los scripts `instalar_termux.sh` y `bot_local.py` siguen disponibles para quien también quiera manejar el bot desde Termux. No configures el bot solo para usar la interfaz web.
