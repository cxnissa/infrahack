"""Servidor de Canal 0 (spec 02). Tarea 1: versión mínima que arranca.

Rutas por ahora: GET /, GET /api/estado (vacío), GET /ws, estáticos /web y /audio.
Las demás rutas de B llegan en la tarea 5.
"""
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

import bus
from estado import config, reloj

app = FastAPI(title="Canal 0")

app.mount("/web", StaticFiles(directory=config.WEB_DIR, check_dir=False), name="web")
app.mount("/data", StaticFiles(directory=config.DATA_DIR, check_dir=False), name="data")
app.mount("/audio",StaticFiles(directory=config.AUDIO_DIR, check_dir=False), name="audio")


def estado_vacio() -> dict:
    """Estado del contrato §2 sin nada. Se reemplaza por servicio.estado_actual() en la tarea 4."""
    return {
        "reloj": reloj.ahora().isoformat(timespec="seconds"),
        "unidades": [],
        "focos": [],
        "pedidos": [],
        "personas": [],
        "alertas": [],
        "sugerencias": [],
        "eventos": [],
    }


@app.get("/")
def index():
    ruta = config.WEB_DIR / "index.html"
    if ruta.exists():
        return FileResponse(ruta)
    return HTMLResponse("<h1>Canal 0</h1><p>Servidor arriba. El mapa (web/index.html) llega en la spec 03.</p>")


@app.get("/api/estado")
def api_estado():
    return estado_vacio()


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    bus._clientes.add(websocket)
    try:
        await websocket.send_json({"tipo": "estado", "estado": estado_vacio()})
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
