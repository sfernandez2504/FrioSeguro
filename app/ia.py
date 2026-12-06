"""IA generativa con OpenAI: informes de incidentes y chat sobre los datos.

Si no hay OPENAI_API_KEY, se usa una plantilla para que el sistema siga funcionando
(útil para pruebas automáticas y para demos sin internet).
"""
import json

from app import config, monitor

# ---------------------------------------------------------------------------
# Prompt engineering: rol + contexto + formato de salida + restricciones.
# ---------------------------------------------------------------------------
PROMPT_SISTEMA_INFORME = f"""Eres un especialista en cadena de frío de un centro de salud del Perú.
Redactas informes técnicos de incidentes de temperatura en refrigeradoras de vacunas.

Reglas:
- El rango seguro es de {config.TEMP_MIN} °C a {config.TEMP_MAX} °C.
- Usa SOLO los datos entregados; no inventes cifras ni lotes de vacunas.
- Escribe en español, en tono formal y claro, en Markdown.
- Usa exactamente estas secciones:
  ## Resumen
  ## Datos del incidente
  ## Posibles causas
  ## Acciones inmediatas recomendadas
  ## Evaluación de riesgo para las vacunas (Bajo / Medio / Alto, con justificación)
- Recuerda que la decisión final sobre descartar vacunas la toma el responsable de inmunizaciones.
- Máximo 300 palabras."""

PROMPT_SISTEMA_CHAT = f"""Eres el asistente de FríoSeguro, un sistema de monitoreo de refrigeradoras de vacunas.
Respondes preguntas del personal de salud usando SOLO los datos en formato JSON que se te entregan.
El rango seguro es {config.TEMP_MIN}-{config.TEMP_MAX} °C. Si los datos no alcanzan para responder, dilo.
Responde en español, breve (máximo 120 palabras), con cifras concretas y horas."""


def _cliente():
    from openai import OpenAI

    return OpenAI(api_key=config.OPENAI_API_KEY)


def _preguntar(sistema: str, usuario: str) -> str:
    respuesta = _cliente().chat.completions.create(
        model=config.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": sistema},
            {"role": "user", "content": usuario},
        ],
    )
    return respuesta.choices[0].message.content.strip()


def _datos_incidente(incidente: dict) -> dict:
    lecturas = monitor.lecturas_de_incidente(incidente)
    return {
        "refrigeradora": config.REFRIGERADORAS.get(incidente["refrigeradora_id"], incidente["refrigeradora_id"]),
        "tipo": "temperatura ALTA" if incidente["tipo"] == "ALTA" else "temperatura BAJA (riesgo de congelamiento)",
        "inicio": incidente["inicio"],
        "fin": incidente["fin"] or "en curso",
        "duracion_minutos": monitor.duracion_minutos(incidente),
        "temperatura_extrema_C": incidente["temp_extrema"],
        "cantidad_lecturas": len(lecturas),
        "lecturas": lecturas[-40:],  # limitamos para no gastar tokens de más
    }


def _informe_plantilla(datos: dict) -> str:
    return (
        "## Resumen\n"
        f"Se detectó {datos['tipo']} en la {datos['refrigeradora']}.\n\n"
        "## Datos del incidente\n"
        f"- Inicio: {datos['inicio']}\n- Fin: {datos['fin']}\n"
        f"- Duración: {datos['duracion_minutos']} min\n"
        f"- Temperatura extrema: {datos['temperatura_extrema_C']} °C\n\n"
        "## Acciones inmediatas recomendadas\n"
        "- Verificar el cierre de la puerta y el suministro eléctrico.\n"
        "- No usar las vacunas hasta que el responsable de inmunizaciones las evalúe.\n\n"
        "_Informe generado con plantilla (sin OPENAI_API_KEY configurada)._"
    )


def generar_informe(incidente: dict) -> str:
    datos = _datos_incidente(incidente)
    if not config.OPENAI_API_KEY:
        return _informe_plantilla(datos)
    try:
        return _preguntar(
            PROMPT_SISTEMA_INFORME,
            "Redacta el informe del siguiente incidente:\n" + json.dumps(datos, ensure_ascii=False, indent=2),
        )
    except Exception as error:  # sin internet, sin saldo, etc.
        return _informe_plantilla(datos) + f"\n\n_Error al consultar OpenAI: {error}_"


def responder_chat(pregunta: str, contexto: dict) -> str:
    if not config.OPENAI_API_KEY:
        return "El chat con IA necesita una OPENAI_API_KEY en el archivo .env."
    try:
        return _preguntar(
            PROMPT_SISTEMA_CHAT,
            f"Datos del sistema:\n{json.dumps(contexto, ensure_ascii=False)}\n\nPregunta: {pregunta}",
        )
    except Exception as error:
        return f"No se pudo consultar a OpenAI: {error}"
