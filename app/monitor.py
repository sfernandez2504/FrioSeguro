"""Lógica de negocio: registra lecturas y abre/cierra incidentes automáticamente."""
from datetime import datetime

from app import config, db


def evaluar(temperatura: float) -> str | None:
    """Devuelve 'ALTA', 'BAJA' o None si está dentro del rango seguro."""
    if temperatura > config.TEMP_MAX:
        return "ALTA"
    if temperatura < config.TEMP_MIN:
        return "BAJA"
    return None


MARGEN = 0.5  # histéresis: evita abrir/cerrar incidentes sin parar cerca del límite


def _recuperada(temperatura: float, tipo: str) -> bool:
    """El incidente solo se cierra cuando la temperatura vuelve con margen al rango."""
    if tipo == "ALTA":
        return temperatura <= config.TEMP_MAX - MARGEN
    return temperatura >= config.TEMP_MIN + MARGEN


def incidente_abierto(con, refrigeradora_id: int):
    return con.execute(
        "SELECT * FROM incidentes WHERE refrigeradora_id = ? AND fin IS NULL",
        (refrigeradora_id,),
    ).fetchone()


def registrar_lectura(refrigeradora_id: int, temperatura: float, fecha: str | None = None) -> dict:
    """Guarda la lectura y actualiza incidentes.

    Devuelve un dict con el 'evento' ocurrido: None, 'INCIDENTE_ABIERTO' o
    'INCIDENTE_CERRADO', y el id del incidente afectado.
    """
    fecha = fecha or datetime.now().isoformat(timespec="seconds")
    tipo = evaluar(temperatura)
    evento, incidente_id = None, None

    with db.conectar() as con:
        con.execute(
            "INSERT INTO lecturas (refrigeradora_id, temperatura, fecha) VALUES (?, ?, ?)",
            (refrigeradora_id, temperatura, fecha),
        )
        abierto = incidente_abierto(con, refrigeradora_id)

        if tipo and not abierto:
            cur = con.execute(
                "INSERT INTO incidentes (refrigeradora_id, inicio, temp_extrema, tipo) VALUES (?, ?, ?, ?)",
                (refrigeradora_id, fecha, temperatura, tipo),
            )
            evento, incidente_id = "INCIDENTE_ABIERTO", cur.lastrowid

        elif tipo and abierto:
            incidente_id = abierto["id"]
            mas_extrema = (
                temperatura > abierto["temp_extrema"]
                if abierto["tipo"] == "ALTA"
                else temperatura < abierto["temp_extrema"]
            )
            if mas_extrema:
                con.execute(
                    "UPDATE incidentes SET temp_extrema = ? WHERE id = ?",
                    (temperatura, incidente_id),
                )

        elif not tipo and abierto and _recuperada(temperatura, abierto["tipo"]):
            con.execute("UPDATE incidentes SET fin = ? WHERE id = ?", (fecha, abierto["id"]))
            evento, incidente_id = "INCIDENTE_CERRADO", abierto["id"]

    return {"evento": evento, "incidente_id": incidente_id, "estado": tipo or "OK"}


def obtener_incidente(incidente_id: int) -> dict | None:
    with db.conectar() as con:
        fila = con.execute("SELECT * FROM incidentes WHERE id = ?", (incidente_id,)).fetchone()
    return dict(fila) if fila else None


def lecturas_de_incidente(incidente: dict) -> list[dict]:
    """Lecturas de la refrigeradora durante el incidente (con algo de contexto)."""
    with db.conectar() as con:
        filas = con.execute(
            """SELECT temperatura, fecha FROM lecturas
               WHERE refrigeradora_id = ? AND fecha >= ? AND fecha <= COALESCE(?, '9999')
               ORDER BY fecha""",
            (incidente["refrigeradora_id"], incidente["inicio"], incidente["fin"]),
        ).fetchall()
    return [dict(f) for f in filas]


def guardar_informe(incidente_id: int, informe: str) -> None:
    with db.conectar() as con:
        con.execute("UPDATE incidentes SET informe = ? WHERE id = ?", (informe, incidente_id))


def duracion_minutos(incidente: dict) -> float | None:
    if not incidente.get("fin"):
        return None
    inicio = datetime.fromisoformat(incidente["inicio"])
    fin = datetime.fromisoformat(incidente["fin"])
    return round((fin - inicio).total_seconds() / 60, 1)
