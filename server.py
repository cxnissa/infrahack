"""Servidor de Canal 0 (spec 02, tarea 5): rutas de B del contrato §5, WebSocket y loop de 1 s.

La voz (voz/api.py, de Cony) se monta solo si existe.
Al arrancar se borra la base (el reloj simulado también vuelve a empezar, y eventos viejos
quedarían "en el futuro"). Con CONSERVAR_BD=1 se conserva.
"""
import asyncio
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Body, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import bus
from estado import config, db, reloj, servicio
from estado.parte import generar_parte

_tareas: set = set()  # referencias para que asyncio no descarte tareas en segundo plano


def _lanzar(corrutina) -> None:
    t = asyncio.create_task(corrutina)
    _tareas.add(t)
    t.add_done_callback(_tareas.discard)


async def difundir_estado() -> None:
    """Manda el estado actual a todos los navegadores conectados."""
    await bus.broadcast({"tipo": "estado", "estado": servicio.estado_actual()})


async def tick() -> None:
    """Un paso del loop de 1 s: estado a la web y aviso de alertas nuevas.

    Las alertas se emiten en segundo plano: el agente tarda (TTS) y no debe frenar el reloj de la pantalla.
    """
    if bus._clientes:
        await difundir_estado()
    for alerta in servicio.alertas_nuevas():
        _lanzar(bus.emitir("alerta_nueva", alerta))


async def _loop() -> None:
    while True:
        try:
            await tick()
        except Exception as e:  # el loop nunca debe morir
            print("[server] error en el loop de 1 s:", e)
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.getenv("CONSERVAR_BD"):
        servicio.reset()
    tarea = asyncio.create_task(_loop())
    yield
    tarea.cancel()


app = FastAPI(title="Canal 0", lifespan=lifespan)

app.mount("/web", StaticFiles(directory=config.WEB_DIR, check_dir=False), name="web")
app.mount("/data", StaticFiles(directory=config.DATA_DIR, check_dir=False), name="data")
app.mount("/audio", StaticFiles(directory=config.AUDIO_DIR, check_dir=False), name="audio")


@app.get("/")
def index():
    ruta = config.WEB_DIR / "index.html"
    if ruta.exists():
        return FileResponse(ruta)
    return HTMLResponse("<h1>Canal 0</h1><p>Servidor arriba, pero falta web/index.html.</p>")


@app.get("/api/estado")
def api_estado():
    return servicio.estado_actual()


@app.post("/api/evento")
async def api_evento(ev: dict = Body(...)):
    """Registra un evento tal cual (pruebas y plan B). No dispara al agente."""
    guardado = servicio.registrar_evento(ev)
    await difundir_estado()
    return guardado


@app.post("/api/eventos/{ev_id}/corregir")
async def api_corregir(ev_id: str, cambios: dict = Body(...)):
    try:
        ev = servicio.corregir_evento(ev_id, cambios)
    except KeyError:
        raise HTTPException(404, f"No existe el evento {ev_id}")
    await difundir_estado()
    return ev


async def _decidir(sug_id: str, accion: str) -> dict:
    try:
        sug = servicio.decidir_sugerencia(sug_id, accion)
    except KeyError:
        raise HTTPException(404, f"No existe la sugerencia {sug_id}")
    except ValueError as e:
        raise HTTPException(409, str(e))
    await difundir_estado()
    _lanzar(bus.emitir("decision", sug))  # el agente anuncia por radio sin hacer esperar a la operadora
    return sug


@app.post("/api/sugerencias/{sug_id}/aprobar")
async def api_aprobar(sug_id: str):
    return await _decidir(sug_id, "aprobar")


@app.post("/api/sugerencias/{sug_id}/descartar")
async def api_descartar(sug_id: str):
    return await _decidir(sug_id, "descartar")


class Salto(BaseModel):
    minutos: float


@app.post("/api/reloj/saltar")
async def api_saltar(salto: Salto):
    reloj.saltar(salto.minutos)
    await difundir_estado()
    return {"reloj": reloj.ahora().isoformat(timespec="seconds")}


@app.post("/api/reset")
async def api_reset():
    servicio.reset()
    await difundir_estado()
    return {"ok": True}


@app.get("/api/linea_de_tiempo")
def api_linea_de_tiempo():
    """Todos los eventos en orden (insumo de la spec 07)."""
    return db.listar()


@app.get("/api/parte.md")
def api_parte():
    """El parte de la emergencia en Markdown (spec 07), listo para descargar."""
    texto = generar_parte(db.listar(), servicio.estado_actual(), servicio.lugares())
    return Response(texto, media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="parte.md"'})


@app.get("/caja-negra")
def caja_negra():
    ruta = config.WEB_DIR / "caja-negra.html"
    if ruta.exists():
        return FileResponse(ruta)
    return HTMLResponse("<h1>Caja negra</h1><p>Falta web/caja-negra.html.</p>")


@app.get("/senapred")
def vista_senapred():
    """Vista de solo lectura para Senapred: solicitudes de evacuación, situación y registro."""
    ruta = config.WEB_DIR / "senapred.html"
    if ruta.exists():
        return FileResponse(ruta)
    return HTMLResponse("<h1>Vista Senapred</h1><p>Falta web/senapred.html.</p>")


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    bus._clientes.add(websocket)
    try:
        await websocket.send_json({"tipo": "estado", "estado": servicio.estado_actual()})
        while True:
            await websocket.receive_text()  # solo esperamos a que se desconecte
    except WebSocketDisconnect:
        pass
    finally:
        bus._clientes.discard(websocket)


# La voz (Cony) se monta solo si ya existe.
try:
    from voz.api import router as voz_router
    app.include_router(voz_router)
except ImportError as e:
    print("voz no disponible todavía:", e)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=config.PORT)
