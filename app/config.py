"""Configuración central: lee las variables del archivo .env."""
import os

from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-mini").strip()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

DB_PATH = os.getenv("DB_PATH", "data/frioseguro.db")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

# Rango seguro para vacunas (°C)
TEMP_MIN = float(os.getenv("TEMP_MIN", "2.0"))
TEMP_MAX = float(os.getenv("TEMP_MAX", "8.0"))

REFRIGERADORAS = {
    1: "Refrigeradora 1 - Vacunatorio",
    2: "Refrigeradora 2 - Farmacia",
    3: "Refrigeradora 3 - Almacén",
}
