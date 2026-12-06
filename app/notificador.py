"""Envío de alertas por Telegram (o por consola si no hay token configurado)."""
import httpx

from app import config


def enviar_alerta(mensaje: str) -> bool:
    """Envía el mensaje. Devuelve True si se mandó por Telegram."""
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        print(f"[ALERTA - consola] {mensaje}")
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": config.TELEGRAM_CHAT_ID, "text": mensaje},
            timeout=10,
        )
        r.raise_for_status()
        return True
    except Exception as error:
        print(f"[ALERTA - fallo Telegram: {error}] {mensaje}")
        return False


def enviar_documento(ruta: str, texto: str = "") -> bool:
    """Envía un archivo (por ejemplo, el reporte diario en Excel) por Telegram."""
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        print(f"[REPORTE - consola] {texto} -> {ruta}")
        return False
    try:
        with open(ruta, "rb") as archivo:
            r = httpx.post(
                f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendDocument",
                data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": texto},
                files={"document": archivo},
                timeout=30,
            )
        r.raise_for_status()
        return True
    except Exception as error:
        print(f"[REPORTE - fallo Telegram: {error}] {ruta}")
        return False
