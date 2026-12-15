import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot_video import avisar, manejar_mensaje  # noqa: E402

VISTOS = set()  # Evita repetir reintentos de Telegram en la misma instancia


class handler(BaseHTTPRequestHandler):
    def responder(self, codigo, texto):
        self.send_response(codigo)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(texto.encode("utf-8"))

    def do_GET(self):
        self.responder(200, "Webhook activo")

    def do_POST(self):
        secreto = os.environ.get("WEBHOOK_SECRET", "")
        recibido = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not secreto or not hmac.compare_digest(
            secreto.encode(), recibido.encode()
        ):
            self.responder(401, "No autorizado")
            return

        try:
            largo = int(self.headers.get("Content-Length", 0))
            update = json.loads(self.rfile.read(largo))
            numero = update["update_id"]
        except (ValueError, KeyError, TypeError):
            self.responder(400, "Petición no válida")
            return

        if numero not in VISTOS:
            VISTOS.add(numero)
            try:
                mensaje = update.get("message") or {}
                atendido = manejar_mensaje(mensaje)
                dueno = os.environ.get("OWNER_ID", "").strip()
                if (not atendido
                        and str((mensaje.get("from") or {}).get("id")) == dueno):
                    avisar(mensaje["chat"]["id"],
                           "Envíame un enlace. Ejemplo: https://... 720")
            except Exception as error:
                print("ERROR webhook:", type(error).__name__, error)

        self.responder(200, "ok")
