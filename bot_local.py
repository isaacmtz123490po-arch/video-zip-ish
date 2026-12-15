"""Bot por long polling para iSH, Termux o cualquier PC (sin URL pública)."""
import os
import sys
import time

from bot_video import api, avisar, manejar_mensaje

FALTANTES = [
    v for v in ("TELEGRAM_BOT_TOKEN", "OWNER_ID")
    if not os.environ.get(v, "").strip()
]


def preparar_webhook():
    """getUpdates no funciona mientras haya un webhook registrado."""
    url = api("getWebhookInfo").get("url")
    if not url:
        return
    if "--quitar-webhook" not in sys.argv:
        sys.exit(
            f"Este bot tiene un webhook activo: {url}\n"
            "Quitarlo apaga el bot de Vercel. Si es lo que quieres:\n"
            "  python3 bot_local.py --quitar-webhook\n"
            "Para probar sin afectarlo, usa el token de otro bot."
        )
    api("deleteWebhook")
    print("Webhook eliminado.")


def main():
    if FALTANTES:
        sys.exit(f"Faltan variables de entorno: {', '.join(FALTANTES)}")

    preparar_webhook()
    print("Bot activo. Ctrl+C para salir.")
    siguiente = 0

    while True:
        try:
            updates = api(
                "getUpdates",
                timeout=(15, 60),
                data={"offset": siguiente, "timeout": 30}
            )
            for update in updates:
                siguiente = update["update_id"] + 1
                mensaje = update.get("message") or {}
                dueno = os.environ["OWNER_ID"].strip()
                if (not manejar_mensaje(mensaje)
                        and str((mensaje.get("from") or {}).get("id")) == dueno):
                    avisar(mensaje["chat"]["id"],
                           "Envíame un enlace. Ejemplo: https://... 720")
        except RuntimeError as error:
            print("ERROR:", error)
            time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        sys.exit(f"ERROR: {error}")
    except KeyboardInterrupt:
        print("\nBot detenido.")
