#!/usr/bin/env python3
"""Interfaz web local para descargar un video a ZIP mediante Termux."""
import json
import mimetypes
import os
import re
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import video_zip

HOST = "127.0.0.1"
PORT = int(os.environ.get("VIDEO_ZIP_PORT", "8765"))
video_zip.MAX_BYTES = 49 * 1024 * 1024
WEB = Path(__file__).resolve().parent / "web"
LOCK = threading.Lock()

class Handler(BaseHTTPRequestHandler):
    server_version = "VideoZipLocal/1.0"

    def log_message(self, fmt, *args):
        print("[web] " + (fmt % args))

    def send_bytes(self, code, content_type, payload, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlparse(self.path).path
        target = {"/": "index.html", "/index.html": "index.html", "/manifest.webmanifest": "manifest.webmanifest", "/sw.js": "sw.js"}.get(path)
        if not target:
            self.send_bytes(404, "text/plain; charset=utf-8", b"No encontrado")
            return
        file = WEB / target
        mime = {"manifest.webmanifest": "application/manifest+json", "sw.js": "text/javascript"}.get(target, mimetypes.guess_type(target)[0] or "application/octet-stream")
        self.send_bytes(200, mime + ("; charset=utf-8" if mime.startswith("text/") or "javascript" in mime else ""), file.read_bytes(), {"Service-Worker-Allowed": "/"} if target == "sw.js" else None)

    def do_POST(self):
        if urlparse(self.path).path != "/api/download":
            self.send_json(404, {"error": "Ruta no encontrada."}); return
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            self.send_json(403, {"error": "Origen no permitido."}); return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 16_384: raise ValueError
            data = json.loads(self.rfile.read(length))
            url = str(data.get("url", "")).strip()
            quality = int(data.get("quality", 1080))
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError
            if quality not in (360, 480, 720, 1080, 1440, 2160): raise ValueError
        except (ValueError, TypeError, json.JSONDecodeError):
            self.send_json(400, {"error": "Enlace o calidad no válidos."}); return

        with LOCK, tempfile.TemporaryDirectory(prefix="video_zip_") as folder:
            root = Path(folder)
            try:
                video = video_zip.obtener_video(url, root, quality)
                video_zip.CARPETA_SALIDA = str(root / "zips")
                archive = video_zip.crear_zip(video)
                payload = archive.read_bytes()
                name = re.sub(r"[^A-Za-z0-9_.-]", "_", archive.name)[:150] or "video.zip"
                self.send_bytes(200, "application/zip", payload, {"Content-Disposition": f'attachment; filename="{name}"'})
            except Exception as exc:
                print("[web] download error:", type(exc).__name__, str(exc)[:250])
                self.send_json(502, {"error": "No se pudo obtener el video. Comprueba el enlace, la conexión y que el sitio permita la descarga."})

    def send_json(self, code, data):
        self.send_bytes(code, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode())

if __name__ == "__main__":
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Interfaz lista: http://127.0.0.1:{PORT}")
    print("Solo accesible desde este teléfono. Ctrl+C para detener.")
    try: httpd.serve_forever()
    except KeyboardInterrupt: print("\nServidor detenido.")
    finally: httpd.server_close()
