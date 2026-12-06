"""Base de datos SQLite: lecturas de temperatura e incidentes."""
import os
import sqlite3
from contextlib import contextmanager

from app import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS lecturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    refrigeradora_id INTEGER NOT NULL,
    temperatura REAL NOT NULL,
    fecha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS incidentes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    refrigeradora_id INTEGER NOT NULL,
    inicio TEXT NOT NULL,
    fin TEXT,
    temp_extrema REAL NOT NULL,
    tipo TEXT NOT NULL,           -- 'ALTA' o 'BAJA'
    informe TEXT
);
CREATE INDEX IF NOT EXISTS idx_lecturas_ref_fecha ON lecturas(refrigeradora_id, fecha);
"""


def _ruta() -> str:
    return config.DB_PATH


@contextmanager
def conectar():
    ruta = _ruta()
    carpeta = os.path.dirname(ruta)
    if carpeta:
        os.makedirs(carpeta, exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def inicializar() -> None:
    with conectar() as con:
        con.executescript(ESQUEMA)
