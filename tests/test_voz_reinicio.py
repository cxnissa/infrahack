"""Reinicio a mitad de proceso y clip_id con rutas raras (revisión ultra)."""
import asyncio

from fastapi import FastAPI
from fastapi.testclient import TestClient

from estado import reloj
from voz import api


def test_clip_id_con_ruta_se_rechaza():
    app = FastAPI()
    app.include_router(api.router)
    c = TestClient(app)
    for malo in ("../../etc/passwd", "/tmp/x", "a/b", "c01.", ""):
        r = c.post("/api/clip", json={"clip_id": malo}).json()
        assert "inválido" in r.get("error", ""), malo


def test_emitir_mensajes_no_escribe_tras_reiniciar(monkeypatch):
    escritos = []
    monkeypatch.setattr(api, "servicio", type("S", (), {
        "registrar_evento": staticmethod(lambda ev: escritos.append(ev) or {"id": "x", **ev}),
        "estado_actual": staticmethod(lambda: {})})())
    async def nada(_): pass
    monkeypatch.setattr(api.bus, "broadcast", nada)
    msg = [{"para": "151", "texto": "t", "audio_url": None, "motivo": "respuesta"}]
    gen = reloj.generacion
    reloj.reiniciar()  # se reinicia mientras el agente "hablaba"
    asyncio.run(api._emitir_mensajes(msg, gen))
    assert escritos == []
    asyncio.run(api._emitir_mensajes(msg))  # con la generación actual sí escribe
    assert len(escritos) == 1
