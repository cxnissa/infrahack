"""Rutas de la voz (spec 01 tarea 6 + spec 05 tarea 3), montadas en server.py con include_router.

/api/clip, /api/texto, /api/demo/siguiente, /api/demo/reiniciar, y los handlers del bus
(`alerta_nueva`, `decision`) para que Central hable por radio.
"""
import asyncio
import json
import os
import re

from fastapi import APIRouter, Request

import bus
from estado import reloj
from . import agente, config, pipeline

try:
    from estado import servicio
except ImportError:  # B aún no sube servicio.py: las rutas responden error en vez de caerse
    servicio = None

router = APIRouter()

PAUSA_AGENTE = 1.5  # s: que no se pise con el final del clip que suena en el navegador
CLIPS = config.AUDIO / "clips"
_puntero = 0
_tareas: set = set()  # referencias para que asyncio no descarte las tareas en segundo plano


CLIP_ID_VALIDO = re.compile(r"^[A-Za-z0-9_-]+$")  # sin "/" ni ".." para no salir de audio/clips


def _vigente(gen: int) -> bool:
    """False si hubo un reinicio desde que empezó la tarea: no hay que escribir en la emergencia nueva."""
    return gen == reloj.generacion


def _lanzar(corrutina) -> None:
    t = asyncio.create_task(corrutina)
    _tareas.add(t)
    t.add_done_callback(_tareas.discard)


def _pasos() -> list[dict]:
    pasos = json.loads((config.DATA / "guion.json").read_text())["pasos"]
    if os.getenv("DEMO_MODO", "corta") == "corta":
        pasos = [p for p in pasos if p.get("corta")]
    return pasos


async def _estado() -> None:
    await bus.broadcast({"tipo": "estado", "estado": servicio.estado_actual()})


async def _emitir_mensajes(mensajes: list[dict], gen: int | None = None) -> None:
    gen = reloj.generacion if gen is None else gen
    for m in mensajes:
        if not _vigente(gen):
            return
        ev = servicio.registrar_evento({
            "fuente": "agente", "emisor": "Central", "receptor": m["para"], "tipo": "mensaje_agente",
            "texto_original": m["texto"], "audio_url": m["audio_url"], "confianza": 1.0, "detalle": m["motivo"]})
        await bus.broadcast({"tipo": "radio", "id": ev["id"], "de": "Central", **m})
    if mensajes:
        await _estado()


async def _registrar(ev: dict) -> dict:
    """Guarda el evento de radio y avisa a la web (transcripción + estado)."""
    ev = {**ev, "fuente": "radio", "receptor": ev.get("receptor") or "Central"}
    guardado = servicio.registrar_evento(ev)
    await bus.broadcast({"tipo": "transcripcion", "clip_id": ev.get("clip_id"),
                         "texto": ev.get("texto_original", ""), "evento_id": guardado["id"]})
    await _estado()
    return guardado


async def _reaccionar(guardado: dict, gen: int | None = None) -> None:
    gen = reloj.generacion if gen is None else gen
    await asyncio.sleep(PAUSA_AGENTE)
    if not _vigente(gen):
        return
    try:
        await _emitir_mensajes(await agente.reaccionar_evento(guardado, servicio.estado_actual()), gen)
    except Exception as e:  # el agente nunca debe botar el servidor
        await bus.broadcast({"tipo": "error", "mensaje": f"agente: {e}"})


async def _escuchar_y_reaccionar(ev: dict, gen: int | None = None) -> dict:
    gen = reloj.generacion if gen is None else gen
    if not _vigente(gen):  # se reinició mientras se procesaba el clip
        return {"error": "se reinició la demo mientras se procesaba"}
    guardado = await _registrar(ev)
    _lanzar(_reaccionar(guardado, gen))
    return guardado


async def _clip_completo(ruta: str, clip_id: str) -> None:
    """Para el modo demo: todo en segundo plano."""
    gen = reloj.generacion
    try:
        ev = await pipeline.procesar_clip(ruta, clip_id)
        if not _vigente(gen):
            return
        if ev.get("confianza") == 0 and not ev.get("texto_original"):
            await bus.broadcast({"tipo": "error", "mensaje": f"No se pudo transcribir {clip_id}"})
        guardado = await _registrar(ev)
        await _reaccionar(guardado, gen)
    except Exception as e:
        await bus.broadcast({"tipo": "error", "mensaje": f"{clip_id}: {e}"})


def _sin_servicio():
    return {"error": "estado/servicio.py todavía no existe"}


@router.post("/api/clip")
async def api_clip(request: Request):
    if servicio is None:
        return _sin_servicio()
    if "multipart" in request.headers.get("content-type", ""):
        form = await request.form()
        archivo = form["archivo"]
        CLIPS.mkdir(parents=True, exist_ok=True)
        n = 1
        while (CLIPS / f"subido_{n}.wav").exists():
            n += 1
        clip_id = f"subido_{n}"
        ruta = CLIPS / f"{clip_id}.wav"
        ruta.write_bytes(await archivo.read())
    else:
        clip_id = str((await request.json()).get("clip_id", ""))
        if not CLIP_ID_VALIDO.match(clip_id):
            return {"error": "clip_id inválido (solo letras, números, _ y -)"}
        ruta = CLIPS / f"{clip_id}.wav"
        if not ruta.exists():
            return {"error": f"no existe el clip {clip_id}"}
    gen = reloj.generacion
    await bus.broadcast({"tipo": "procesando", "clip_id": clip_id, "audio_url": f"/audio/clips/{clip_id}.wav"})
    return await _escuchar_y_reaccionar(await pipeline.procesar_clip(str(ruta), clip_id), gen)


@router.post("/api/texto")
async def api_texto(body: dict):
    if servicio is None:
        return _sin_servicio()
    clip_id = body.get("clip_id")
    gen = reloj.generacion
    return await _escuchar_y_reaccionar(await pipeline.procesar_texto(body["texto"], clip_id), gen)


@router.post("/api/demo/siguiente")
async def demo_siguiente():
    global _puntero
    if servicio is None:
        return _sin_servicio()
    pasos = _pasos()
    if _puntero >= len(pasos):
        return {"accion": "fin"}
    paso = pasos[_puntero]
    _puntero += 1
    if paso.get("accion") == "saltar":
        reloj.saltar(paso.get("minutos", 6))
        await _estado()
        return {"accion": "saltar", "minutos": paso.get("minutos", 6)}
    if paso.get("accion") == "aprobar":
        return {"accion": "aprobar"}
    clip_id = paso["clip_id"]
    url = f"/audio/clips/{clip_id}.wav"
    await bus.broadcast({"tipo": "procesando", "clip_id": clip_id, "audio_url": url})
    _lanzar(_clip_completo(str(CLIPS / f"{clip_id}.wav"), clip_id))
    return {"clip_id": clip_id, "audio_url": url}


@router.post("/api/demo/reiniciar")
async def demo_reiniciar():
    global _puntero
    _puntero = 0
    return {"ok": True}


async def _on_alerta(alerta: dict) -> None:
    gen = reloj.generacion
    await _emitir_mensajes(await agente.reaccionar_alerta(alerta, servicio.estado_actual()), gen)


async def _on_decision(sugerencia: dict) -> None:
    gen = reloj.generacion
    await _emitir_mensajes(await agente.anunciar_decision(sugerencia), gen)


bus.on("alerta_nueva", _on_alerta)
bus.on("decision", _on_decision)
