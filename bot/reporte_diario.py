"""Bot de automatización: genera el registro diario de temperaturas en Excel.

Reemplaza la hoja de control en papel que la enfermera llena a mano dos veces al día.

Ejecutar:
    python -m bot.reporte_diario --ahora               # genera el reporte de hoy y termina
    python -m bot.reporte_diario --ahora --fecha 2026-12-05
    python -m bot.reporte_diario                       # queda programado todos los días a las 23:55
"""
import argparse
import os
import time
from datetime import date

import schedule
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app import config, db, notificador

CARPETA = "reportes"
ROJO = PatternFill("solid", fgColor="F8D7DA")
VERDE = PatternFill("solid", fgColor="D1E7DD")
ENCABEZADO = PatternFill("solid", fgColor="1F4E79")


def _encabezados(hoja, columnas: list[str]) -> None:
    hoja.append(columnas)
    for celda in hoja[hoja.max_row]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = ENCABEZADO
        celda.alignment = Alignment(horizontal="center")
    for i, _ in enumerate(columnas, start=1):
        hoja.column_dimensions[chr(64 + i)].width = 24


def generar_reporte(dia: str | None = None) -> str:
    dia = dia or date.today().isoformat()
    db.inicializar()
    with db.conectar() as con:
        lecturas = con.execute(
            "SELECT refrigeradora_id, temperatura, fecha FROM lecturas WHERE fecha LIKE ? ORDER BY fecha",
            (f"{dia}%",),
        ).fetchall()
        incidentes = con.execute(
            "SELECT * FROM incidentes WHERE inicio LIKE ? ORDER BY inicio", (f"{dia}%",)
        ).fetchall()

    libro = Workbook()

    # Hoja 1: resumen por refrigeradora
    resumen = libro.active
    resumen.title = "Resumen"
    resumen.append([f"FríoSeguro - Registro diario de cadena de frío - {dia}"])
    resumen["A1"].font = Font(bold=True, size=14)
    resumen.append([f"Rango seguro: {config.TEMP_MIN} °C a {config.TEMP_MAX} °C"])
    resumen.append([])
    _encabezados(resumen, ["Refrigeradora", "Lecturas", "Mínima (°C)", "Máxima (°C)", "Promedio (°C)", "Incidentes", "Estado del día"])
    for ref_id, nombre in config.REFRIGERADORAS.items():
        temps = [l["temperatura"] for l in lecturas if l["refrigeradora_id"] == ref_id]
        n_inc = sum(1 for i in incidentes if i["refrigeradora_id"] == ref_id)
        if temps:
            fila = [nombre, len(temps), min(temps), max(temps), round(sum(temps) / len(temps), 2), n_inc]
        else:
            fila = [nombre, 0, "-", "-", "-", n_inc]
        fila.append("CONFORME" if n_inc == 0 else "CON INCIDENTES")
        resumen.append(fila)
        resumen.cell(resumen.max_row, 7).fill = VERDE if n_inc == 0 else ROJO

    # Hoja 2: incidentes
    hoja_inc = libro.create_sheet("Incidentes")
    _encabezados(hoja_inc, ["Refrigeradora", "Tipo", "Inicio", "Fin", "Temp. extrema (°C)"])
    for i in incidentes:
        hoja_inc.append([config.REFRIGERADORAS.get(i["refrigeradora_id"]), i["tipo"], i["inicio"], i["fin"] or "En curso", i["temp_extrema"]])

    # Hoja 3: todas las lecturas
    hoja_lec = libro.create_sheet("Lecturas")
    _encabezados(hoja_lec, ["Fecha y hora", "Refrigeradora", "Temperatura (°C)"])
    for l in lecturas:
        hoja_lec.append([l["fecha"], l["refrigeradora_id"], l["temperatura"]])
        if not (config.TEMP_MIN <= l["temperatura"] <= config.TEMP_MAX):
            hoja_lec.cell(hoja_lec.max_row, 3).fill = ROJO

    os.makedirs(CARPETA, exist_ok=True)
    ruta = os.path.join(CARPETA, f"registro_{dia}.xlsx")
    libro.save(ruta)

    texto = f"📋 Registro diario {dia}: {len(lecturas)} lecturas, {len(incidentes)} incidente(s)."
    notificador.enviar_documento(ruta, texto)
    print(f"Reporte generado: {ruta}")
    return ruta


def main() -> None:
    parser = argparse.ArgumentParser(description="Bot de reporte diario FríoSeguro")
    parser.add_argument("--ahora", action="store_true", help="generar el reporte inmediatamente y salir")
    parser.add_argument("--fecha", help="día a reportar (AAAA-MM-DD). Por defecto, hoy")
    parser.add_argument("--hora", default="23:55", help="hora diaria programada (HH:MM)")
    args = parser.parse_args()

    if args.ahora:
        generar_reporte(args.fecha)
        return

    schedule.every().day.at(args.hora).do(generar_reporte)
    print(f"Bot programado: generará el registro todos los días a las {args.hora}. Ctrl+C para salir.")
    while True:
        schedule.run_pending()
        time.sleep(20)


if __name__ == "__main__":
    main()
