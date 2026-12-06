import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import bus
from voz import agente, api, pipeline


class FakeServicio:
    def __init__(self):
        self.eventos = []

    def registrar_evento(self, ev):
        ev = {**ev, "id": f"ev_{len(self.eventos) + 1:04d}"}
        self.eventos.append(ev)
        return ev

    def estado_actual(self):
        return {"unidades": [], "pedidos": [], "eventos": self.eventos}


class WS:
    def __init__(self):
        self.msgs = []

    async def send_json(self, m):
        self.msgs.append(m)


@pytest.fixture
def ctx(monkeypatch):
    srv, ws = FakeServicio(), WS()
    monkeypatch.setattr(api, "servicio", srv)
    monkeypatch.setattr(api, "PAUSA_AGENTE", 0)
    monkeypatch.setattr(api, "_puntero", 0)
    bus._clientes.clear()
    bus._clientes.add(ws)

    async def texto(texto, clip_id=None, **k):
        return {"emisor": "151", "tipo": "llegada", "confianza": 0.9, "texto_original": texto, "clip_id": clip_id,
                "pedido": {"recurso": "agua", "estado": "pendiente"}}
    monkeypatch.setattr(pipeline, "procesar_texto", texto)

    async def sin_tts(t):
        return None
    monkeypatch.setattr("voz.tts.hablar", sin_tts)
    return srv, ws


def test_texto_registra_y_agente_responde(ctx):
    srv, ws = ctx

    async def flujo():
        ev = await api._escuchar_y_reaccionar(await pipeline.procesar_texto("hola", None))
        await asyncio.gather(*api._tareas)
        return ev
    asyncio.run(flujo())
    tipos = [m["tipo"] for m in ws.msgs]
    assert "transcripcion" in tipos and "radio" in tipos
    assert [e["fuente"] for e in srv.eventos] == ["radio", "agente"]
    assert srv.eventos[1]["tipo"] == "mensaje_agente"


def test_agente_no_se_responde_a_si_mismo(ctx):
    srv, _ = ctx
    asyncio.run(api._emitir_mensajes([{"texto": "x", "para": "151", "motivo": "respuesta", "audio_url": None}]))
    assert asyncio.run(agente.reaccionar_evento(srv.eventos[0], {})) == []


def test_alerta_y_decision_por_bus(ctx):
    srv, ws = ctx
    a = {"tipo": "silencio", "texto": "151 sin reportar hace 8 min", "ref": "151"}
    asyncio.run(bus.emitir("alerta_nueva", a))
    asyncio.run(bus.emitir("decision", {"zona_id": "villa_alto_aromos", "estado": "aprobada"}))
    assert [m["motivo"] for m in ws.msgs if m["tipo"] == "radio"] == ["silencio", "evacuacion"]


def test_demo_corta_recorre_guion(ctx, monkeypatch):
    monkeypatch.setenv("DEMO_MODO", "corta")
    llamadas = []

    async def falso(ruta, clip_id=None, **k):
        llamadas.append(clip_id)
        return {"emisor": "141", "tipo": "otro", "confianza": 0.9, "texto_original": "x", "clip_id": clip_id}
    monkeypatch.setattr(pipeline, "procesar_clip", falso)
    monkeypatch.setattr(api.reloj, "saltar", lambda m: llamadas.append(f"saltar{m}"))
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as c:
        r = [c.post("/api/demo/siguiente").json() for _ in range(6)]
        assert [x.get("clip_id") or x.get("accion") for x in r] == ["c01", "c03", "saltar", "c05", "aprobar", "fin"]
        assert c.post("/api/demo/reiniciar").json() == {"ok": True}
        assert c.post("/api/demo/siguiente").json()["clip_id"] == "c01"
        assert c.post("/api/clip", json={"clip_id": "no_existe"}).json()["error"]
