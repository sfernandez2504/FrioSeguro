"""API REST de FríoSeguro (FastAPI). Recibe datos IoT y expone la información.

Ejecutar:  uvicorn app.api:app --reload
Documentación interactiva:  http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import config, db, ia, monitor, notificador


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    db.inicializar()
    yield


app = FastAPI(title="FríoSeguro API", version="1.0.0", lifespan=ciclo_de_vida)


class Lectura(BaseModel):
    refrigeradora_id: int = Field(..., ge=1, examples=[1])
    temperatura: float = Field(..., ge=-40, le=60, examples=[5.2])
    fecha: str | None = Field(None, description="ISO 8601. Si se omite se usa la hora del servidor.")


class Pregunta(BaseModel):
    pregunta: str = Field(..., min_length=3, max_length=500)


def _nombre(refrigeradora_id: int) -> str:
    return config.REFRIGERADORAS.get(refrigeradora_id, f"Refrigeradora {refrigeradora_id}")


def _cerrar_incidente(incidente_id: int) -> None:
    """Tarea en segundo plano: genera el informe con IA y avisa por Telegram."""
    incidente = monitor.obtener_incidente(incidente_id)
    informe = ia.generar_informe(incidente)
    monitor.guardar_informe(incidente_id, informe)
    notificador.enviar_alerta(
        f"✅ {_nombre(incidente['refrigeradora_id'])} volvió al rango seguro.\n"
        f"Duración del incidente: {monitor.duracion_minutos(incidente)} min. "
        f"Temperatura extrema: {incidente['temp_extrema']} °C.\n"
        "El informe del incidente ya está disponible en el panel."
    )


@app.get("/")
def salud():
    return {"servicio": "FríoSeguro", "estado": "ok"}


@app.post("/lecturas", status_code=201)
def recibir_lectura(lectura: Lectura, tareas: BackgroundTasks):
    resultado = monitor.registrar_lectura(lectura.refrigeradora_id, lectura.temperatura, lectura.fecha)

    if resultado["evento"] == "INCIDENTE_ABIERTO":
        icono = "🔥" if resultado["estado"] == "ALTA" else "🧊"
        tareas.add_task(
            notificador.enviar_alerta,
            f"{icono} ALERTA: {_nombre(lectura.refrigeradora_id)} está a {lectura.temperatura} °C "
            f"(rango seguro {config.TEMP_MIN}-{config.TEMP_MAX} °C). Revise la refrigeradora de inmediato.",
        )
    elif resultado["evento"] == "INCIDENTE_CERRADO":
        tareas.add_task(_cerrar_incidente, resultado["incidente_id"])

    return resultado


@app.get("/lecturas")
def listar_lecturas(refrigeradora_id: int | None = None, limite: int = 500):
    sql = "SELECT * FROM lecturas"
    params: list = []
    if refrigeradora_id:
        sql += " WHERE refrigeradora_id = ?"
        params.append(refrigeradora_id)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limite)
    with db.conectar() as con:
        filas = con.execute(sql, params).fetchall()
    return [dict(f) for f in reversed(filas)]


@app.get("/estado")
def estado_actual():
    """Última lectura de cada refrigeradora y si tiene un incidente abierto."""
    respuesta = []
    with db.conectar() as con:
        for ref_id, nombre in config.REFRIGERADORAS.items():
            ultima = con.execute(
                "SELECT temperatura, fecha FROM lecturas WHERE refrigeradora_id = ? ORDER BY id DESC LIMIT 1",
                (ref_id,),
            ).fetchone()
            abierto = monitor.incidente_abierto(con, ref_id)
            respuesta.append({
                "refrigeradora_id": ref_id,
                "nombre": nombre,
                "temperatura": ultima["temperatura"] if ultima else None,
                "fecha": ultima["fecha"] if ultima else None,
                "estado": abierto["tipo"] if abierto else "OK",
            })
    return respuesta


@app.get("/incidentes")
def listar_incidentes():
    with db.conectar() as con:
        filas = con.execute("SELECT * FROM incidentes ORDER BY id DESC").fetchall()
    return [dict(f) | {"duracion_min": monitor.duracion_minutos(dict(f))} for f in filas]


@app.post("/incidentes/{incidente_id}/informe")
def regenerar_informe(incidente_id: int):
    incidente = monitor.obtener_incidente(incidente_id)
    if not incidente:
        raise HTTPException(404, "Incidente no encontrado")
    informe = ia.generar_informe(incidente)
    monitor.guardar_informe(incidente_id, informe)
    return {"incidente_id": incidente_id, "informe": informe}


@app.post("/chat")
def chat(p: Pregunta):
    contexto = {
        "estado_actual": estado_actual(),
        "incidentes": listar_incidentes()[:20],
        "ultimas_lecturas": listar_lecturas(limite=150),
    }
    for inc in contexto["incidentes"]:
        inc.pop("informe", None)  # no hace falta mandar los informes completos
    return {"respuesta": ia.responder_chat(p.pregunta, contexto)}
