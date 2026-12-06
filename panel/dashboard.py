"""Panel web de FríoSeguro (Streamlit).

Ejecutar:  streamlit run panel/dashboard.py
"""
import os
import sys

import httpx
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import config  # noqa: E402
from bot.reporte_diario import generar_reporte  # noqa: E402

API = config.API_URL

st.set_page_config(page_title="FríoSeguro", page_icon="🧊", layout="wide")


def api_get(ruta: str, **params):
    try:
        r = httpx.get(f"{API}{ruta}", params=params, timeout=10)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError:
        return None


def api_post(ruta: str, json=None, timeout=90):
    r = httpx.post(f"{API}{ruta}", json=json, timeout=timeout)
    r.raise_for_status()
    return r.json()


st.title("🧊 FríoSeguro")
st.caption(f"Monitoreo de cadena de frío de vacunas · Rango seguro: {config.TEMP_MIN} °C a {config.TEMP_MAX} °C")

if api_get("/") is None:
    st.error(f"No se puede conectar con la API en {API}. Inicia la API con: `uvicorn app.api:app --reload`")
    st.stop()

tab_monitor, tab_incidentes, tab_chat, tab_reportes = st.tabs(
    ["📈 Monitoreo en vivo", "🚨 Incidentes", "🤖 Asistente IA", "📋 Reportes"]
)

ETIQUETAS = {"OK": "🟢 Normal", "ALTA": "🔴 Temperatura ALTA", "BAJA": "🔵 Temperatura BAJA"}

with tab_monitor:

    @st.fragment(run_every=3)
    def monitoreo_en_vivo():
        estado = api_get("/estado") or []
        columnas = st.columns(len(estado) or 1)
        for col, ref in zip(columnas, estado):
            with col:
                temp = ref["temperatura"]
                st.metric(ref["nombre"], f"{temp:.1f} °C" if temp is not None else "—")
                st.markdown(ETIQUETAS.get(ref["estado"], ref["estado"]))

        lecturas = api_get("/lecturas", limite=300) or []
        if lecturas:
            df = pd.DataFrame(lecturas)
            df["fecha"] = pd.to_datetime(df["fecha"])
            df["refrigeradora"] = df["refrigeradora_id"].map(lambda i: f"R{i}")
            tabla = df.pivot_table(index="fecha", columns="refrigeradora", values="temperatura")
            tabla["Límite máx."] = config.TEMP_MAX
            tabla["Límite mín."] = config.TEMP_MIN
            series = ["Límite máx.", "Límite mín."] + sorted(c for c in tabla.columns if c.startswith("R"))
            colores = ["#d62728", "#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd"][: len(series)]
            st.line_chart(tabla[series], height=380, color=colores)
        else:
            st.info("Aún no hay lecturas. Inicia el simulador: `python -m simulador.sensores`")

    monitoreo_en_vivo()

with tab_incidentes:
    incidentes = api_get("/incidentes") or []
    if not incidentes:
        st.success("No se han registrado incidentes.")
    for inc in incidentes:
        nombre = config.REFRIGERADORAS.get(inc["refrigeradora_id"], inc["refrigeradora_id"])
        estado = "EN CURSO" if not inc["fin"] else f"{inc['duracion_min']} min"
        icono = "🔥" if inc["tipo"] == "ALTA" else "🧊"
        with st.expander(f"{icono} #{inc['id']} · {nombre} · {inc['inicio']} · {inc['temp_extrema']} °C · {estado}"):
            if inc["informe"]:
                st.markdown(inc["informe"])
            else:
                st.caption("El informe se genera automáticamente cuando la temperatura vuelve al rango seguro.")
            if st.button("✨ Generar informe con IA", key=f"inf{inc['id']}"):
                with st.spinner("Redactando informe..."):
                    api_post(f"/incidentes/{inc['id']}/informe")
                st.rerun()

with tab_chat:
    st.write("Pregunta en lenguaje natural sobre las temperaturas y los incidentes.")
    st.caption("Ejemplos: *¿Qué refrigeradora tuvo más problemas hoy?* · *¿Cuánto duró el último incidente?*")
    if "historial" not in st.session_state:
        st.session_state.historial = []
    for rol, texto in st.session_state.historial:
        st.chat_message(rol).write(texto)
    if pregunta := st.chat_input("Escribe tu pregunta"):
        st.chat_message("user").write(pregunta)
        with st.spinner("Pensando..."):
            respuesta = api_post("/chat", {"pregunta": pregunta})["respuesta"]
        st.chat_message("assistant").write(respuesta)
        st.session_state.historial += [("user", pregunta), ("assistant", respuesta)]

with tab_reportes:
    st.write("El bot genera este registro automáticamente cada día y lo envía por Telegram. "
             "También puedes generarlo ahora:")
    dia = st.date_input("Día del reporte")
    if st.button("📋 Generar registro en Excel"):
        ruta = generar_reporte(dia.isoformat())
        with open(ruta, "rb") as archivo:
            st.download_button("⬇️ Descargar", archivo, file_name=os.path.basename(ruta))
