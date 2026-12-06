# Imagen de la API de FríoSeguro.
# Se construye automáticamente en GitHub Actions (no necesitas Docker en tu PC).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/app/data/frioseguro.db

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY bot/ bot/
COPY simulador/ simulador/
COPY panel/ panel/

# Usuario sin privilegios (buena práctica de seguridad)
RUN useradd --create-home frio && mkdir -p /app/data && chown -R frio /app
USER frio

EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')" || exit 1

# Render y otras plataformas indican el puerto en la variable PORT
CMD ["sh", "-c", "uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
