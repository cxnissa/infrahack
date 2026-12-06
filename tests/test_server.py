"""Rutas de B del contrato §5, con TestClient (sin lifespan: no corre el loop ni borra la base)."""
import asyncio

import pytest
from fastapi.testclient import TestClient

import bus
import server
from estado import db, reloj, servicio


@pytest.fixture
def cliente(tmp_path, monkeypatch, lugares):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "prueba.db")
    monkeypatch.setattr(servicio, "_lugares_cache", lugares)
    monkeypatch.setattr(servicio, "_alertas_vistas", set())
    monkeypatch.setattr(bus, "_handlers", {})  # que el agente de voz no hable (ni llame a la red)
    reloj.reiniciar()
    yield TestClient(server.app)
    db.cerrar()
    reloj.reiniciar()


def llegada(**extra):
    return {"fuente": "radio", "emisor": "151", "tipo": "llegada", "lugar_id": "aromos_p5", **extra}


def test_estado_vacio_al_inicio(cliente):
    est = cliente.get("/api/estado").json()
    assert est["unidades"] == [] and est["eventos"] == []
    assert est["reloj"].startswith("2026-12-06T15:40")


def test_post_evento_cambia_el_estado(cliente):
    ev = cliente.post("/api/evento", json=llegada(pedido={"recurso": "agua", "estado": "pendiente"})).json()
    assert ev["id"] == "ev_0001"
    est = cliente.get("/api/estado").json()
    assert est["unidades"][0]["id"] == "151" and est["pedidos"][0]["recurso"] == "agua"


def test_corregir_evento_y_404(cliente):
    ev = cliente.post("/api/evento", json={"fuente": "radio", "emisor": None, "tipo": "llegada", "confianza": 0.4}).json()
    r = cliente.post(f"/api/eventos/{ev['id']}/corregir", json={"emisor": "141", "lugar_id": "acacias_p3"})
    assert r.status_code == 200 and r.json()["corregido"] is True
    assert cliente.get("/api/estado").json()["unidades"][0]["id"] == "141"
    assert cliente.post("/api/eventos/ev_9999/corregir", json={"emisor": "151"}).status_code == 404


def test_aprobar_y_descartar_registran_la_decision(cliente):
    a = cliente.post("/api/sugerencias/evac_villa_alto_aromos/aprobar")
    d = cliente.post("/api/sugerencias/evac_villa_alto_aromos/descartar")
    assert a.status_code == d.status_code == 200
    assert a.json()["estado"] == "aprobada" and d.json()["estado"] == "descartada"
    tipos = [(e["tipo"], e["decision"]["accion"]) for e in cliente.get("/api/linea_de_tiempo").json()]
    assert tipos == [("decision", "aprobar"), ("decision", "descartar")]


def test_decision_avisa_al_bus(cliente):
    recibidas = []

    async def handler(sug):
        recibidas.append(sug)

    bus.on("decision", handler)
    cliente.post("/api/sugerencias/evac_villa_alto_aromos/aprobar")
    assert recibidas and recibidas[0]["id"] == "evac_villa_alto_aromos"


def test_saltar_el_reloj(cliente):
    cliente.post("/api/evento", json=llegada())
    antes = cliente.get("/api/estado").json()["unidades"][0]["min_sin_reporte"]
    r = cliente.post("/api/reloj/saltar", json={"minutos": 6})
    assert r.status_code == 200
    despues = cliente.get("/api/estado").json()["unidades"][0]["min_sin_reporte"]
    assert 5.8 <= despues - antes <= 6.2
    assert cliente.post("/api/reloj/saltar", json={"minutos": "mucho"}).status_code == 422


def test_reset(cliente):
    cliente.post("/api/evento", json=llegada())
    cliente.post("/api/reloj/saltar", json={"minutos": 10})
    assert cliente.post("/api/reset").json() == {"ok": True}
    est = cliente.get("/api/estado").json()
    assert est["unidades"] == [] and est["reloj"].startswith("2026-12-06T15:40")


def test_linea_de_tiempo_en_orden(cliente):
    cliente.post("/api/evento", json=llegada())
    cliente.post("/api/evento", json=llegada(emisor="141"))
    assert [e["id"] for e in cliente.get("/api/linea_de_tiempo").json()] == ["ev_0001", "ev_0002"]


def test_websocket_manda_el_estado_al_conectar(cliente):
    cliente.post("/api/evento", json=llegada())
    with cliente.websocket_connect("/ws") as ws:
        msg = ws.receive_json()
    assert msg["tipo"] == "estado" and msg["estado"]["unidades"][0]["id"] == "151"


def test_cada_cambio_se_difunde_por_websocket(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()  # estado inicial
        cliente.post("/api/evento", json=llegada())
        assert ws.receive_json()["estado"]["unidades"][0]["id"] == "151"
        cliente.post("/api/reloj/saltar", json={"minutos": 6})
        assert ws.receive_json()["tipo"] == "estado"


def test_index_y_estaticos(cliente):
    assert cliente.get("/").status_code == 200
    assert cliente.get("/web/app.js").status_code == 200
    assert "centro" in cliente.get("/data/lugares.json").json()


def test_tick_difunde_y_avisa_alertas_nuevas(cliente, monkeypatch):
    avisadas = []

    async def handler(alerta):
        avisadas.append(alerta["id"])

    bus.on("alerta_nueva", handler)
    alertas = [{"id": "a1"}]
    monkeypatch.setattr(servicio, "estado_actual", lambda: {"alertas": alertas, "unidades": []})

    async def correr():
        await server.tick()
        await server.tick()  # la misma alerta no se avisa dos veces
        alertas.append({"id": "a2"})
        await server.tick()
        await asyncio.sleep(0)  # deja correr las tareas en segundo plano
        await asyncio.sleep(0)

    asyncio.run(correr())
    assert avisadas == ["a1", "a2"]
