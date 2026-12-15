"""Lógica de Telegram: recibe un mensaje y responde con el video en ZIP."""
import os
import re
import tempfile
from pathlib import Path

import requests

import video_zip

LIMITE_TELEGRAM = 49 * 1024 * 1024  # Los bots suben máximo 50 MB
CALIDADES = (2160, 1440, 1080, 720, 480, 360)

video_zip.MAX_BYTES = LIMITE_TELEGRAM
video_zip.TIEMPO_FFMPEG = 200


def api(metodo, timeout=30, **kwargs):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    try:
        respuesta = requests.post(
            f"https://api.telegram.org/bot{token}/{metodo}",
            timeout=timeout, **kwargs
        )
        datos = respuesta.json()
    except (requests.RequestException, ValueError) as error:
        # El mensaje original puede incluir el token en la URL
        raise RuntimeError(
            f"Sin respuesta de Telegram ({type(error).__name__})"
        ) from None
    if not datos.get("ok"):
        raise RuntimeError(f"Telegram: {datos.get('description')}")
    return datos["result"]


def avisar(chat_id, texto):
    api("sendMessage", data={"chat_id": chat_id, "text": texto[:4000]})


def leer_peticion(texto):
    """Acepta 'URL', 'URL 720' o '/video URL 720p'."""
    url = re.search(r"https?://\S+", texto)
    if not url:
        return None, 1080
    resto = texto.replace(url.group(0), " ")
    calidad = re.search(r"(?<!\d)(360|480|720|1080|1440|2160)p?(?!\d)", resto)
    return url.group(0), int(calidad.group(1)) if calidad else 1080


def descargar_y_enviar(chat_id, url, maximo):
    """Si no cabe en Telegram, baja de calidad automáticamente."""
    for calidad in [c for c in CALIDADES if c <= maximo]:
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)
            try:
                video = video_zip.obtener_video(url, carpeta, calidad)
                video_zip.CARPETA_SALIDA = str(carpeta / "zip")
                zip_final = video_zip.crear_zip(video)
                if zip_final.stat().st_size > 50 * 1024 * 1024:
                    raise video_zip.ArchivoMuyGrande()
            except video_zip.ArchivoMuyGrande:
                print(f"{calidad}p no cabe, probando menor calidad")
                continue

            real = video_zip.calidad_real(video)
            with open(zip_final, "rb") as f:
                api(
                    "sendDocument",
                    timeout=(15, 90),
                    data={
                        "chat_id": chat_id,
                        "caption": f"{real}p" if real else "Listo"
                    },
                    files={"document": (zip_final.name, f, "application/zip")}
                )
            return

    avisar(
        chat_id,
        "El video pesa más de 50 MB en todas las calidades disponibles "
        "y Telegram no permite que un bot lo suba."
    )


def manejar_mensaje(mensaje):
    """Devuelve True si el mensaje traía un enlace y ya se atendió."""
    chat_id = (mensaje.get("chat") or {}).get("id")
    autor = str((mensaje.get("from") or {}).get("id"))

    if autor != os.environ.get("OWNER_ID", "").strip():
        return False

    url, maximo = leer_peticion(mensaje.get("text") or "")
    if not url:
        return False

    try:
        avisar(chat_id, f"Descargando (máx. {maximo}p)...")
        descargar_y_enviar(chat_id, url, maximo)
    except Exception as error:
        print("ERROR:", type(error).__name__, error)
        avisar(chat_id, f"No se pudo descargar: {str(error)[:500]}")

    return True
