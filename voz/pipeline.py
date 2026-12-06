"""Clip de audio o texto -> evento (sin id). Nunca lanza excepciones hacia el servidor."""
import json
import time
from pathlib import Path

from . import config
from .llm import ErrorLLM, extraer_evento
from .normalizar import normalizar
from .stt import ErrorEscucha, transcribir


def lugares() -> dict:
    return json.loads((config.DATA / "lugares.json").read_text())


def _evento_error(texto: str, clip_id, detalle: str) -> dict:
    return {
        "t": None, "fuente": "radio", "emisor": None, "receptor": "Central", "tipo": "otro",
        "lugar": None, "lugar_id": None, "detalle": detalle, "pedido": None, "fuego": None,
        "personas": None, "confianza": 0.0, "texto_original": texto, "clip_id": clip_id,
        "audio_url": f"/audio/clips/{clip_id}.wav" if clip_id else None,
        "decision": None, "corregido": False,
    }


def _texto_plan_b(clip_id) -> str | None:
    if not clip_id:
        return None
    for p in json.loads((config.DATA / "guion.json").read_text()).get("pasos", []):
        if p.get("clip_id") == clip_id:
            return p.get("texto_esperado")
    return None


async def procesar_texto(texto: str, clip_id: str | None = None, confianza_stt: float = 0.9,
                         contexto: dict | None = None, perfil: str = "principal",
                         tiempos: dict | None = None) -> dict:
    t0 = time.perf_counter()
    try:
        crudo = await extraer_evento(texto, contexto, perfil=perfil)
        if tiempos is not None:
            tiempos["llm"] = time.perf_counter() - t0
        ev = normalizar(crudo, texto, confianza_stt, lugares())
    except (ErrorLLM, KeyError, ValueError, TypeError, AttributeError) as e:
        return _evento_error(texto, clip_id, f"error al interpretar: {e}")
    ev["clip_id"] = clip_id
    ev["audio_url"] = f"/audio/clips/{clip_id}.wav" if clip_id else None
    return ev


async def procesar_clip(ruta_wav: str, clip_id: str | None = None, perfil: str = "principal",
                        tiempos: dict | None = None) -> dict:
    clip_id = clip_id or Path(ruta_wav).stem
    t0 = time.perf_counter()
    if config.PLAN_B_TEXTO and _texto_plan_b(clip_id):
        texto, conf = _texto_plan_b(clip_id), 0.9  # plan B declarado: texto del guion, LLM real
    else:
        try:
            stt = await transcribir(ruta_wav)
        except ErrorEscucha as e:
            return _evento_error("", clip_id, f"no se pudo transcribir: {e}")
        except Exception as e:  # archivo corrupto, etc.
            return _evento_error("", clip_id, f"error inesperado en STT: {type(e).__name__}: {e}")
        texto, conf = stt["texto"], stt["confianza_stt"]
    if tiempos is not None:
        tiempos["stt"] = time.perf_counter() - t0
    if not texto.strip():
        return _evento_error("", clip_id, "audio sin voz reconocible")
    return await procesar_texto(texto, clip_id, conf, perfil=perfil, tiempos=tiempos)
