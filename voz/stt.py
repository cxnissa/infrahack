"""ElevenLabs Scribe: clip .wav -> texto.

POST https://api.elevenlabs.io/v1/speech-to-text  (multipart, header xi-api-key)
`keyterms` = lista de strings: se manda como un campo multipart repetido por término
(doc: ≤1000 términos, ≤50 caracteres y ≤5 palabras c/u, sin < > { } [ ] \\).
"""
import json
import math
import re
from pathlib import Path

import httpx

from . import config

URL = "https://api.elevenlabs.io/v1/speech-to-text"
TIMEOUT = 20.0
_PROHIBIDOS = re.compile(r"[<>{}\[\]\\]")


class ErrorEscucha(Exception):
    pass


def cargar_keyterms() -> list[str]:
    ruta = config.DATA / "vocabulario.json"
    if not ruta.exists():
        return []
    terminos = json.loads(ruta.read_text()).get("keyterms", [])
    limpios = []
    for t in terminos:
        t = _PROHIBIDOS.sub("", t).strip()
        if t and len(t) <= 50 and len(t.split()) <= 5:
            limpios.append(t)
    return limpios


def _confianza(resp: dict) -> float:
    logs = [p["logprob"] for p in resp.get("words", []) if p.get("type", "word") == "word" and p.get("logprob") is not None]
    if logs:
        return round(sum(math.exp(l) for l in logs) / len(logs), 3)
    if resp.get("language_probability") is not None:
        return float(resp["language_probability"])
    return 0.8


async def transcribir(ruta_wav: str, keyterms: bool = True, modelo: str | None = None) -> dict:
    """-> {"texto", "confianza_stt", "palabras", "modelo", "keyterms"}. Lanza ErrorEscucha si falla."""
    if not config.ELEVENLABS_API_KEY:
        raise ErrorEscucha("falta ELEVENLABS_API_KEY en .env")
    ruta = Path(ruta_wav)
    if not ruta.exists():
        raise ErrorEscucha(f"no existe {ruta_wav}")

    modelo = modelo or config.ELEVENLABS_STT_MODEL
    campos: dict = {"model_id": modelo, "language_code": "spa", "tag_audio_events": "false"}
    usados = cargar_keyterms() if keyterms else []
    if usados:
        campos["keyterms"] = usados  # httpx repite el campo multipart una vez por término

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(
                URL,
                headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                data=campos,
                files={"file": (ruta.name, ruta.read_bytes(), "audio/wav")},
            )
    except httpx.HTTPError as e:
        raise ErrorEscucha(f"Scribe no respondió: {type(e).__name__}: {e}") from e
    if r.status_code != 200:
        raise ErrorEscucha(f"Scribe HTTP {r.status_code}: {r.text[:300]}")

    resp = r.json()
    return {
        "texto": (resp.get("text") or "").strip(),
        "confianza_stt": _confianza(resp),
        "palabras": [p for p in resp.get("words", []) if p.get("type", "word") == "word"],
        "modelo": modelo,
        "keyterms": len(usados),
    }
