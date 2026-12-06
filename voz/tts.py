"""ElevenLabs TTS -> wav con filtro de radio y pitido de cambio. Con caché por voz + modelo + texto.

hablar(texto) -> "/audio/out/<sha1[:10]>.wav" o None si falla (el mensaje igual se muestra como texto).
"""
import hashlib
import logging

import httpx
import numpy as np

from . import config, radio_filtro

log = logging.getLogger(__name__)

URL = "https://api.elevenlabs.io/v1/text-to-speech/{voz}"
SR = 16000
TIMEOUT = 15.0
SALIDA = config.AUDIO / "out"


def _pitido(sr: int = SR, hz: float = 1000.0, ms: int = 120, db: float = -12.0) -> np.ndarray:
    t = np.arange(int(sr * ms / 1000)) / sr
    return (np.sin(2 * np.pi * hz * t) * 10 ** (db / 20)).astype(np.float32)


def _procesar(pcm: bytes) -> np.ndarray:
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    x = radio_filtro.aplicar(x, SR, "normal")
    return np.concatenate([x, np.zeros(int(0.05 * SR), np.float32), _pitido()])


async def hablar(texto: str) -> str | None:
    texto = (texto or "").strip()
    if not texto:
        return None
    clave = f"{config.ELEVENLABS_VOICE_ID}|{config.ELEVENLABS_TTS_MODEL}|{texto}"  # cambiar voz o modelo = audio nuevo
    nombre = hashlib.sha1(clave.encode("utf-8")).hexdigest()[:10] + ".wav"
    ruta = SALIDA / nombre
    url = f"/audio/out/{nombre}"
    if ruta.exists():
        return url
    if not config.ELEVENLABS_API_KEY or not config.ELEVENLABS_VOICE_ID:
        log.warning("TTS: falta ELEVENLABS_API_KEY o ELEVENLABS_VOICE_ID en .env")
        return None
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(
                URL.format(voz=config.ELEVENLABS_VOICE_ID),
                params={"output_format": "pcm_16000"},
                headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                json={"text": texto, "model_id": config.ELEVENLABS_TTS_MODEL,
                      "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}},
            )
        r.raise_for_status()
        if len(r.content) < 2:
            raise ValueError("audio vacío")
        SALIDA.mkdir(parents=True, exist_ok=True)
        radio_filtro.a_wav(_procesar(r.content), SR, str(ruta))
        return url
    except Exception as e:  # nunca romper la demo por el TTS
        log.warning("TTS falló: %s", e)
        return None
