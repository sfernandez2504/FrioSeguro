import pytest
from fastapi.testclient import TestClient

from app import config


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    """API con una base de datos temporal y sin servicios externos (OpenAI/Telegram)."""
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "prueba.db"))
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "")
    from app.api import app

    with TestClient(app) as c:
        yield c
