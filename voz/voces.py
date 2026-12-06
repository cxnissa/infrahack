"""Lista voces de ElevenLabs y genera una muestra de cada una para elegir.

  python -m voz.voces                 # lista voces (id, nombre, idioma, descripción)
  python -m voz.voces ID1 ID2 ...     # genera audio/out/muestra_<id>.wav con filtro radio
Después poner la elegida en .env como ELEVENLABS_VOICE_ID.
"""
import asyncio
import sys

import httpx

from . import config, tts

FRASE = "Central a ciento cincuenta y uno. Sin reporte hace nueve minutos. Indique ubicación y estado de su personal."


def listar() -> None:
    r = httpx.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": config.ELEVENLABS_API_KEY}, timeout=15)
    r.raise_for_status()
    for v in r.json().get("voices", []):
        l = v.get("labels", {})
        print(v["voice_id"], "|", v["name"], "|", l.get("accent", ""), l.get("gender", ""), l.get("descriptive", ""))


async def muestras(ids: list[str]) -> None:
    for i in ids:
        config.ELEVENLABS_VOICE_ID = i
        # usa un texto distinto por voz para esquivar la caché
        url = await tts.hablar(f"{FRASE} ({i[:4]})")
        print(i, "->", url)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        asyncio.run(muestras(sys.argv[1:]))
    else:
        listar()
