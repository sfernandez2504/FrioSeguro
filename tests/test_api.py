from app import monitor


def enviar(cliente, ref, temp, fecha):
    r = cliente.post("/lecturas", json={"refrigeradora_id": ref, "temperatura": temp, "fecha": fecha})
    assert r.status_code == 201
    return r.json()


def test_salud(cliente):
    assert cliente.get("/").json()["estado"] == "ok"


def test_evaluar_rango():
    assert monitor.evaluar(5.0) is None
    assert monitor.evaluar(8.5) == "ALTA"
    assert monitor.evaluar(1.0) == "BAJA"
    assert monitor.evaluar(2.0) is None and monitor.evaluar(8.0) is None


def test_lectura_normal_no_crea_incidente(cliente):
    resultado = enviar(cliente, 1, 5.0, "2026-12-05T10:00:00")
    assert resultado == {"evento": None, "incidente_id": None, "estado": "OK"}
    assert cliente.get("/incidentes").json() == []


def test_ciclo_completo_de_incidente(cliente):
    enviar(cliente, 2, 6.0, "2026-12-05T10:00:00")
    abierto = enviar(cliente, 2, 9.1, "2026-12-05T10:01:00")
    assert abierto["evento"] == "INCIDENTE_ABIERTO"

    enviar(cliente, 2, 11.4, "2026-12-05T10:02:00")  # empeora: sigue el mismo incidente
    enviar(cliente, 2, 10.0, "2026-12-05T10:03:00")
    cerrado = enviar(cliente, 2, 7.5, "2026-12-05T10:06:00")
    assert cerrado["evento"] == "INCIDENTE_CERRADO"
    assert cerrado["incidente_id"] == abierto["incidente_id"]

    [inc] = cliente.get("/incidentes").json()
    assert inc["tipo"] == "ALTA"
    assert inc["temp_extrema"] == 11.4
    assert inc["duracion_min"] == 5.0
    assert "## Resumen" in inc["informe"]  # informe generado al cerrarse (plantilla sin API key)


def test_histeresis_no_cierra_cerca_del_limite(cliente):
    enviar(cliente, 1, 8.6, "2026-12-05T10:00:00")
    sigue = enviar(cliente, 1, 7.9, "2026-12-05T10:01:00")  # dentro del rango, pero sin margen
    assert sigue["evento"] is None
    assert enviar(cliente, 1, 8.4, "2026-12-05T10:02:00")["evento"] is None  # no abre otro
    assert enviar(cliente, 1, 7.2, "2026-12-05T10:03:00")["evento"] == "INCIDENTE_CERRADO"
    assert len(cliente.get("/incidentes").json()) == 1


def test_incidente_por_temperatura_baja(cliente):
    enviar(cliente, 3, 1.2, "2026-12-05T10:00:00")
    enviar(cliente, 3, -0.5, "2026-12-05T10:01:00")
    [inc] = cliente.get("/incidentes").json()
    assert inc["tipo"] == "BAJA" and inc["temp_extrema"] == -0.5 and inc["fin"] is None


def test_estado_actual(cliente):
    enviar(cliente, 1, 4.4, "2026-12-05T10:00:00")
    enviar(cliente, 2, 9.0, "2026-12-05T10:00:00")
    estado = {e["refrigeradora_id"]: e for e in cliente.get("/estado").json()}
    assert estado[1]["estado"] == "OK" and estado[1]["temperatura"] == 4.4
    assert estado[2]["estado"] == "ALTA"
    assert estado[3]["temperatura"] is None


def test_validacion_de_datos(cliente):
    r = cliente.post("/lecturas", json={"refrigeradora_id": 1, "temperatura": 999})
    assert r.status_code == 422


def test_chat_sin_api_key(cliente):
    r = cliente.post("/chat", json={"pregunta": "¿Cómo están las refrigeradoras?"})
    assert "OPENAI_API_KEY" in r.json()["respuesta"]
