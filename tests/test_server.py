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


def fuego_a_la_villa(cliente):
    cliente.post("/api/evento", json=llegada(tipo="avance_fuego", fuego={"lugar_id": "pasaje_5", "hacia": "villa_alto_aromos"}))


def test_aprobar_registra_la_decision_y_no_se_repite(cliente):
    fuego_a_la_villa(cliente)
    a = cliente.post("/api/sugerencias/evac_villa_alto_aromos/aprobar")
    assert a.status_code == 200 and a.json()["estado"] == "aprobada"
    assert cliente.post("/api/sugerencias/evac_villa_alto_aromos/aprobar").status_code == 409  # doble clic
    decisiones = [e for e in cliente.get("/api/linea_de_tiempo").json() if e["tipo"] == "decision"]
    assert len(decisiones) == 1


def test_descartar_y_sugerencia_inexistente(cliente):
    assert cliente.post("/api/sugerencias/evac_nada/aprobar").status_code == 404
    fuego_a_la_villa(cliente)
    d = cliente.post("/api/sugerencias/evac_villa_alto_aromos/descartar")
    assert d.status_code == 200 and d.json()["estado"] == "descartada"


def test_decision_avisa_al_bus(cliente):
    recibidas = []

    async def handler(sug):
        recibidas.append(sug)

    bus.on("decision", handler)
    fuego_a_la_villa(cliente)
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


def test_parte_md_y_caja_negra(cliente):
    cliente.post("/api/evento", json=llegada(t="2026-12-06T15:41:00", confianza=0.9, pedido={"recurso": "agua", "estado": "pendiente"}))
    r = cliente.get("/api/parte.md")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
    assert "attachment" in r.headers["content-disposition"]
    assert "# Parte de emergencia" in r.text and "151 → " not in r.text.split("## Resumen")[0]
    assert cliente.get("/caja-negra").status_code == 200


def test_vista_senapred(cliente):
    r = cliente.get("/senapred")
    assert r.status_code == 200
    assert "Vista Senapred" in r.text


def test_broadcast_saca_al_cliente_lento_sin_frenar_a_los_demas(monkeypatch):
    class Lento:
        async def send_json(self, m):
            await asyncio.sleep(10)

    class Rapido:
        def __init__(self):
            self.recibido = []

        async def send_json(self, m):
            self.recibido.append(m)

    lento, rapido = Lento(), Rapido()
    monkeypatch.setattr(bus, "TIMEOUT_ENVIO", 0.05)
    monkeypatch.setattr(bus, "_clientes", {lento, rapido})
    asyncio.run(bus.broadcast({"tipo": "estado"}))
    assert rapido.recibido == [{"tipo": "estado"}] and bus._clientes == {rapido}
