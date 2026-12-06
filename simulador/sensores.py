"""Simulador de sensores IoT de temperatura para 3 refrigeradoras.

Cada sensor envía su lectura a la API por HTTP cada pocos segundos, como lo haría
un ESP32 con un sensor DS18B20.

Ejecutar:  python -m simulador.sensores
Comandos mientras corre (escribe y presiona Enter):
    a2  -> la refrigeradora 2 se calienta (puerta abierta / corte de luz)
    b3  -> la refrigeradora 3 se enfría demasiado (riesgo de congelamiento)
    n2  -> la refrigeradora 2 vuelve a la normalidad
    n   -> todas vuelven a la normalidad
    q   -> salir
"""
import argparse
import random
import threading
import time

import httpx

from app import config

OBJETIVO = {"normal": 5.0, "alta": 13.0, "baja": -1.5}
modos = {ref_id: "normal" for ref_id in config.REFRIGERADORAS}
temperaturas = {ref_id: round(random.uniform(4.0, 6.0), 2) for ref_id in config.REFRIGERADORAS}
salir = threading.Event()


def siguiente_temperatura(actual: float, modo: str) -> float:
    """Se acerca un 15 % al objetivo del modo, con algo de ruido del sensor."""
    objetivo = OBJETIVO[modo]
    nueva = actual + (objetivo - actual) * 0.15 + random.gauss(0, 0.12)
    return round(nueva, 2)


def leer_comandos() -> None:
    while not salir.is_set():
        try:
            cmd = input().strip().lower()
        except EOFError:
            return
        if cmd == "q":
            salir.set()
        elif cmd == "n":
            for ref_id in modos:
                modos[ref_id] = "normal"
            print(">> Todas las refrigeradoras en modo normal")
        elif len(cmd) >= 2 and cmd[0] in "abn" and cmd[1:].isdigit() and int(cmd[1:]) in modos:
            ref_id = int(cmd[1:])
            modos[ref_id] = {"a": "alta", "b": "baja", "n": "normal"}[cmd[0]]
            print(f">> Refrigeradora {ref_id} en modo {modos[ref_id].upper()}")
        elif cmd:
            print(">> Comando no reconocido. Usa a2, b3, n2, n o q.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulador de sensores FríoSeguro")
    parser.add_argument("--intervalo", type=float, default=3.0, help="segundos entre lecturas")
    parser.add_argument("--api", default=config.API_URL, help="URL de la API")
    args = parser.parse_args()

    print(__doc__)
    threading.Thread(target=leer_comandos, daemon=True).start()

    with httpx.Client(base_url=args.api, timeout=5) as cliente:
        while not salir.is_set():
            linea = []
            for ref_id in config.REFRIGERADORAS:
                temperaturas[ref_id] = siguiente_temperatura(temperaturas[ref_id], modos[ref_id])
                try:
                    r = cliente.post("/lecturas", json={"refrigeradora_id": ref_id, "temperatura": temperaturas[ref_id]})
                    estado = r.json().get("estado", "?")
                except httpx.HTTPError:
                    estado = "SIN CONEXIÓN"
                linea.append(f"R{ref_id}: {temperaturas[ref_id]:5.2f} °C [{estado}]")
            print("  |  ".join(linea))
            salir.wait(args.intervalo)


if __name__ == "__main__":
    main()
