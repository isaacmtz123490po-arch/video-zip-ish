import json
import os
import re
import sys
import time
import shutil
import zipfile
import tempfile
import subprocess
import requests

from email.message import Message
from functools import lru_cache
from urllib.parse import urljoin, urlparse, unquote
from html.parser import HTMLParser
from pathlib import Path

CARPETA_SALIDA = "ZIP_DESCARGAS"
MAX_REDIRECTS = 10
MAX_PROFUNDIDAD_HTML = 2
MAX_CANDIDATOS = 12
REINTENTOS = 4
USER_AGENT = "Mozilla/5.0"

EXTENSIONES = (
    ".mp4", ".webm", ".mov", ".m4v",
    ".mkv", ".avi", ".mpeg", ".mpg"
)

TIPOS_HLS = ("mpegurl",)

# Límites que el bot puede ajustar (None = sin límite)
MAX_BYTES = None
TIEMPO_FFMPEG = 3600


class ArchivoMuyGrande(Exception):
    pass


def buscar_ffmpeg():
    """FFmpeg del sistema o el binario incluido en imageio-ffmpeg (Vercel)."""
    ruta = shutil.which("ffmpeg")
    if not ruta:
        try:
            import imageio_ffmpeg
            ruta = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            return None
    return ruta if ejecuta(ruta) else None


@lru_cache(maxsize=None)
def ejecuta(ruta):
    """Descarta binarios que no arrancan (p. ej. 'Illegal instruction' en iSH)."""
    try:
        subprocess.run(
            [ruta, "-version"], capture_output=True, check=True, timeout=60
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


class VideoParser(HTMLParser):
    """Recoge (url, calidad_declarada) de las etiquetas de una página."""

    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = {k: (v or "") for k, v in attrs}

        if tag in ("video", "source"):
            src = attrs.get("src") or attrs.get("data-src")
            if src:
                pista = " ".join(
                    attrs.get(k, "")
                    for k in ("res", "size", "label", "data-res",
                              "data-quality", "height")
                )
                self.urls.append((src, extraer_calidad(pista + " " + src)))

        elif tag == "meta":
            prop = (
                attrs.get("property") or attrs.get("name") or ""
            ).lower()

            if prop in (
                "og:video",
                "og:video:url",
                "og:video:secure_url",
                "twitter:player:stream"
            ):
                content = attrs.get("content")
                if content:
                    self.urls.append((content, extraer_calidad(content)))

        elif tag == "a":
            href = attrs.get("href", "")
            ruta = urlparse(href).path.lower()
            if ruta.endswith(EXTENSIONES + (".m3u8",)):
                self.urls.append((href, extraer_calidad(href)))


def extraer_calidad(texto):
    valores = re.findall(
        r"(?<!\d)(144|240|360|480|540|720|1080|1440|2160)(?!\d)", texto
    )
    return max((int(v) for v in valores), default=0)


def puntuar(calidad, maximo):
    """Mejor calidad <= máximo; si no hay, la más baja por encima."""
    if 0 < calidad <= maximo:
        return (2, calidad)
    if calidad > maximo:
        return (1, -calidad)
    return (0, 0)


def nombre_seguro(nombre):
    nombre = unquote(nombre)
    nombre = re.sub(r'[\x00-\x1f\\/*?:"<>|]', "_", nombre).strip(" .")
    if not nombre:
        return "video"
    ruta = Path(nombre)
    extension = ruta.suffix[:10]
    base = nombre[:-len(ruta.suffix)] if ruta.suffix else nombre
    base = base.encode("utf-8")[:150].decode("utf-8", "ignore")
    return (base or "video") + extension


def obtener_nombre(response, url):
    mensaje = Message()
    mensaje["Content-Disposition"] = response.headers.get(
        "Content-Disposition", ""
    )
    nombre = mensaje.get_filename() or os.path.basename(urlparse(url).path)
    nombre = nombre_seguro(nombre)

    if Path(nombre).suffix.lower() not in EXTENSIONES:
        tipo = response.headers.get("Content-Type", "").split(";")[0].lower()

        mapa = {
            "video/mp4": ".mp4",
            "video/webm": ".webm",
            "video/quicktime": ".mov",
            "video/x-matroska": ".mkv",
            "video/x-msvideo": ".avi",
            "video/mpeg": ".mpg"
        }

        nombre = Path(nombre).stem + mapa.get(tipo, ".mp4")

    return nombre


def opciones_red(referer):
    opciones = [
        "-protocol_whitelist", "http,https,tcp,tls,crypto,httpproxy",
        "-user_agent", USER_AGENT,
        "-rw_timeout", "30000000"
    ]
    if referer:
        limpio = referer.replace("\r", "").replace("\n", "")
        opciones += ["-headers", f"Referer: {limpio}\r\n"]
    return opciones


def sondear(origen, referer=None):
    """Devuelve el JSON de ffprobe o None si no está o falla."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return sondear_con_ffmpeg(origen, referer)

    remoto = urlparse(str(origen)).scheme in ("http", "https")
    comando = [ffprobe, "-v", "error"]
    if remoto:
        comando += opciones_red(referer)
    comando += ["-show_streams", "-show_programs", "-of", "json", str(origen)]

    try:
        salida = subprocess.run(
            comando, capture_output=True, check=True, timeout=60
        ).stdout
        return json.loads(salida)
    except (subprocess.SubprocessError, ValueError):
        return None


def sondear_con_ffmpeg(origen, referer=None):
    """Interpreta la salida de 'ffmpeg -i' (imageio-ffmpeg no trae ffprobe)."""
    ffmpeg = buscar_ffmpeg()
    if not ffmpeg:
        return None

    comando = [ffmpeg, "-hide_banner"]
    if urlparse(str(origen)).scheme in ("http", "https"):
        comando += opciones_red(referer)
    comando += ["-i", str(origen)]

    try:
        proceso = subprocess.run(comando, capture_output=True, timeout=60)
    except subprocess.SubprocessError:
        return None

    if proceso.returncode < 0:  # FFmpeg se cerró por una señal
        return {"streams": [], "fallo": True}
    texto = proceso.stderr.decode("utf-8", "replace")

    streams, programas, actual = [], [], None
    for linea in texto.splitlines():
        if re.match(r"\s*Program \d+", linea):
            actual = {"streams": [], "tags": {}}
            programas.append(actual)
            continue

        bitrate = re.match(r"\s*variant_bitrate\s*:\s*(\d+)", linea)
        if bitrate and actual is not None:
            actual["tags"]["variant_bitrate"] = bitrate.group(1)
            continue

        pista = re.match(r"\s*Stream #0:(\d+).*?: (Video|Audio): (.*)", linea)
        if pista:
            dato = {"index": int(pista.group(1)),
                    "codec_type": pista.group(2).lower()}
            tamano = re.search(r", (\d{2,5})x(\d{2,5})", pista.group(3))
            if tamano:
                dato["width"] = int(tamano.group(1))
                dato["height"] = int(tamano.group(2))
            streams.append(dato)
            if actual is not None:
                actual["streams"].append(dato)

    if not streams:
        return None
    return {"streams": streams, "programs": programas}


def calidad_de(stream):
    ancho = stream.get("width") or 0
    alto = stream.get("height") or 0
    return min(ancho, alto)


def calidad_real(origen, referer=None):
    info = sondear(origen, referer)
    if not info:
        return 0
    return max(
        (calidad_de(s) for s in info.get("streams", [])
         if s.get("codec_type") == "video"),
        default=0
    )


def descargar_archivo(response, url, destino, cabeceras, sesion):
    """Guarda la respuesta, reanudando con Range si se corta."""
    archivo = destino / obtener_nombre(response, response.url)
    parcial = archivo.with_name(archivo.name + ".part")
    total = int(response.headers.get("Content-Length") or 0)
    escrito = 0
    actual = response

    if MAX_BYTES and total > MAX_BYTES:
        raise ArchivoMuyGrande("El video supera el tamaño permitido.")

    for intento in range(1, REINTENTOS + 1):
        try:
            if actual is None:
                extra = dict(cabeceras)
                if escrito:
                    extra["Range"] = f"bytes={escrito}-"
                actual = sesion.get(
                    url, stream=True, timeout=(15, 60), headers=extra
                )
                actual.raise_for_status()

            if actual.status_code != 206:
                escrito = 0

            with open(parcial, "ab" if escrito else "wb") as f:
                for bloque in actual.iter_content(chunk_size=1024 * 1024):
                    if bloque:
                        f.write(bloque)
                        escrito += len(bloque)
                        if MAX_BYTES and escrito > MAX_BYTES:
                            raise ArchivoMuyGrande(
                                "El video supera el tamaño permitido."
                            )
                        avance = f"{escrito / 1048576:.1f} MB"
                        if total:
                            avance += f" ({min(escrito * 100 // total, 100)}%)"
                        print("\rDescargando:", avance, end="", flush=True)

            if total and escrito < total:
                raise IOError("Descarga incompleta")

            print()
            if escrito == 0:
                raise IOError("El servidor envió un archivo vacío")

            parcial.replace(archivo)
            return archivo

        except (requests.RequestException, IOError) as error:
            if intento == REINTENTOS:
                raise
            print(f"\nReintento {intento}/{REINTENTOS - 1}: {error}")
            time.sleep(2 ** intento)
            actual = None
        finally:
            if actual is not None:
                actual.close()
                actual = None


def descargar_directo(url, destino, maximo, sesion,
                      referer=None, visitadas=None, profundidad=0):
    visitadas = set() if visitadas is None else visitadas

    if url in visitadas:
        raise Exception("Enlace repetido, se omite.")
    visitadas.add(url)

    cabeceras = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    if referer:
        cabeceras["Referer"] = referer

    with sesion.get(
        url, stream=True, timeout=(15, 60), headers=cabeceras
    ) as response:

        response.raise_for_status()

        tipo = response.headers.get("Content-Type", "").lower()
        ruta = urlparse(response.url).path.lower()

        if any(x in tipo for x in TIPOS_HLS) or ruta.endswith(".m3u8"):
            return descargar_hls(response.url, destino, maximo, referer)

        if "text/html" in tipo or "application/xhtml" in tipo:
            if profundidad >= MAX_PROFUNDIDAD_HTML:
                raise Exception("Demasiadas páginas anidadas.")

            parser = VideoParser()
            parser.feed(response.text)

            candidatos = {}
            for enlace, calidad in parser.urls:
                completo = urljoin(response.url, enlace)
                if urlparse(completo).scheme in ("http", "https"):
                    candidatos[completo] = max(
                        calidad, candidatos.get(completo, 0)
                    )

            if not candidatos:
                raise Exception("No se encontró un enlace directo de video.")

            lista = list(candidatos.items())[:MAX_CANDIDATOS]
            if len(lista) > 1:
                print(f"Analizando {len(lista)} fuentes...")
                lista = [
                    (u, c if urlparse(u).path.lower().endswith(".m3u8")
                     else calidad_real(u, response.url) or c)
                    for u, c in lista
                ]
                # Una lista maestra HLS contiene varias calidades
                lista.sort(
                    key=lambda par: puntuar(
                        maximo if urlparse(par[0]).path.lower()
                        .endswith(".m3u8") else par[1], maximo
                    ),
                    reverse=True
                )

            ultimo_error = None
            for candidato, _ in lista:
                try:
                    return descargar_directo(
                        candidato, destino, maximo, sesion,
                        response.url, visitadas, profundidad + 1
                    )
                except Exception as error:
                    ultimo_error = error

            if isinstance(ultimo_error, ArchivoMuyGrande):
                raise ultimo_error
            raise Exception(str(ultimo_error))

        es_video = (
            tipo.startswith("video/")
            or ruta.endswith(EXTENSIONES)
            or "application/octet-stream" in tipo
        )

        if not es_video:
            raise Exception("La URL no parece contener un video descargable.")

        archivo = descargar_archivo(
            response, response.url, destino, cabeceras, sesion
        )

    info = sondear(archivo)
    if buscar_ffmpeg() and not (info or {}).get("fallo") and not (
        info and any(s.get("codec_type") == "video"
                     for s in info.get("streams", []))
    ):
        archivo.unlink()
        raise Exception("El archivo descargado no es un video válido.")

    return archivo


def elegir_pistas(info, maximo):
    """Elige la variante HLS (video + su audio) según la calidad máxima."""
    if not info:
        return [], 0

    opciones = []
    grupos = info.get("programs") or [{"streams": info.get("streams", [])}]

    for grupo in grupos:
        videos = [s for s in grupo.get("streams", [])
                  if s.get("codec_type") == "video"]
        audios = [s for s in grupo.get("streams", [])
                  if s.get("codec_type") == "audio"]
        for video in videos:
            bitrate = int(grupo.get("tags", {}).get("variant_bitrate", 0))
            opciones.append((calidad_de(video), bitrate, video, audios))

    if not opciones:
        return [], 0

    calidad, _, video, audios = max(
        opciones, key=lambda o: (puntuar(o[0], maximo), o[1])
    )

    mapas = ["-map", f"0:{video['index']}"]
    if audios:
        for audio in audios:
            mapas += ["-map", f"0:{audio['index']}"]
    else:
        mapas += ["-map", "0:a?"]

    return mapas, calidad


def descargar_hls(url, destino, maximo, referer=None):
    ffmpeg = buscar_ffmpeg()

    if not ffmpeg:
        raise Exception("HLS detectado. Instala FFmpeg para procesar M3U8.")

    mapas, calidad = elegir_pistas(sondear(url, referer), maximo)
    if calidad:
        print(f"Calidad HLS elegida: {calidad}p")

    ultimo_error = None

    for extension in (".mp4", ".mkv"):
        archivo = destino / f"video_hls{extension}"
        comando = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-stats",
            *opciones_red(referer),
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "10",
            "-i", url,
            *mapas,
            "-c", "copy"
        ]
        if MAX_BYTES:
            comando += ["-fs", str(MAX_BYTES + 1)]
        if extension == ".mp4":
            comando += ["-movflags", "+faststart"]
        comando.append(str(archivo))

        try:
            subprocess.run(comando, check=True, timeout=TIEMPO_FFMPEG)
            if MAX_BYTES and archivo.stat().st_size > MAX_BYTES:
                archivo.unlink()
                raise ArchivoMuyGrande("El video supera el tamaño permitido.")
            return archivo
        except subprocess.CalledProcessError as error:
            ultimo_error = error
            archivo.unlink(missing_ok=True)

    raise Exception(f"FFmpeg no pudo procesar el HLS: {ultimo_error}")


def descargar_con_ytdlp(url, destino, maximo):
    """Respaldo para reproductores JavaScript y DASH (pip install yt-dlp)."""
    import yt_dlp

    opciones = {
        "outtmpl": str(destino / "%(title).80B [%(id)s].%(ext)s"),
        "format": "bv*+ba/b" if buscar_ffmpeg() else "b",
        "format_sort": [f"res:{maximo}"],
        "noplaylist": True,
        "retries": REINTENTOS,
        "fragment_retries": REINTENTOS,
        "merge_output_format": "mp4/mkv"
    }

    if buscar_ffmpeg():
        opciones["ffmpeg_location"] = buscar_ffmpeg()
    if MAX_BYTES:
        opciones["max_filesize"] = MAX_BYTES

    with yt_dlp.YoutubeDL(opciones) as ydl:
        ydl.download([url])

    archivos = [
        a for a in destino.iterdir()
        if a.suffix.lower() in EXTENSIONES
    ]
    if not archivos:
        raise Exception("yt-dlp no produjo ningún video.")

    return max(archivos, key=lambda a: a.stat().st_size)


def crear_zip(archivo):
    os.makedirs(CARPETA_SALIDA, exist_ok=True)

    base = Path(CARPETA_SALIDA) / (archivo.stem + "_descarga")
    nombre_zip = base.with_name(base.name + ".zip")
    numero = 2

    while nombre_zip.exists():
        nombre_zip = base.with_name(f"{base.name}_{numero}.zip")
        numero += 1

    try:
        with zipfile.ZipFile(
            nombre_zip, "x", compression=zipfile.ZIP_STORED
        ) as zipf:
            zipf.write(archivo, arcname=archivo.name)
    except BaseException:
        nombre_zip.unlink(missing_ok=True)
        raise

    return nombre_zip


def obtener_video(url, carpeta, maximo=1080):
    """Método directo y, si falla, yt-dlp."""
    try:
        with requests.Session() as sesion:
            sesion.max_redirects = MAX_REDIRECTS
            return descargar_directo(url, carpeta, maximo, sesion)
    except ArchivoMuyGrande:
        raise
    except Exception as error:
        try:
            import yt_dlp  # noqa: F401
        except ImportError:
            raise Exception(
                f"{error}\nPrueba instalar yt-dlp: pip install yt-dlp"
            )
        print("\nMétodo directo falló, probando yt-dlp...")
        return descargar_con_ytdlp(url, carpeta, maximo)


def procesar_video(url, maximo=1080):
    if urlparse(url).scheme not in ("http", "https"):
        print("URL no válida.")
        return

    try:
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)

            video = obtener_video(url, carpeta, maximo)

            calidad = calidad_real(video)
            zip_final = crear_zip(video)

            print("\nDESCARGA COMPLETADA")
            print("Archivo:", video.name)
            if calidad:
                print(f"Calidad: {calidad}p")
            print("ZIP:", zip_final.resolve())
            print("Tamaño:", round(
                zip_final.stat().st_size / 1024 / 1024, 2
            ), "MB")

    except Exception as error:
        print("\nERROR:", error)


def pedir_calidad():
    validas = (360, 480, 720, 1080, 1440, 2160)
    while True:
        texto = input(
            "Calidad máxima (360/480/720/1080/1440/2160) [1080]: "
        ).strip().lower().rstrip("p")
        if not texto:
            return 1080
        if texto.isdigit() and int(texto) in validas:
            return int(texto)
        print("Opción no válida.")


if __name__ == "__main__":
    print("UNIVERSAL VIDEO ZIP DOWNLOADER")
    print("--------------------------------")

    try:
        maximo = pedir_calidad()

        while True:
            url = input("\nPega una URL (salir para terminar): ").strip()

            if url.lower() == "salir":
                break

            if url:
                procesar_video(url, maximo)

    except (KeyboardInterrupt, EOFError):
        print("\nHasta luego.")
        sys.exit(0)
