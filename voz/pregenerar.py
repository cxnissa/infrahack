"""Pre-genera (y deja en caché) el audio de todo lo que el agente dirá en la demo.

  python -m voz.pregenerar

Corre los eventos de data/eventos_ejemplo.json por el agente más el silencio de 151 y la evacuación.
Con la caché de tts.hablar, la demo funciona aunque ElevenLabs esté lento.
"""
import asyncio
import json

from . import agente, config

ESTADO = {
    "unidades": [{"id": "151", "min_sin_reporte": 9.0}],
    "pedidos": [{"emisor": "151", "recurso": "carabineros", "estado": "pendiente"}],
}


async def main() -> None:
    mensajes = []
    for ev in json.loads((config.DATA / "eventos_ejemplo.json").read_text()):
        mensajes += await agente.reaccionar_evento({**ev, "fuente": "radio"}, ESTADO)
    mensajes += await agente.reaccionar_alerta(
        {"tipo": "silencio", "ref": "151", "texto": "151 sin reportar hace 9 min"}, ESTADO)
    mensajes += await agente.anunciar_decision({"zona_id": "villa_alto_aromos", "estado": "aprobada"})
    for m in mensajes:
        print("OK " if m["audio_url"] else "SIN AUDIO", m["motivo"], "|", m["texto"])
    if any(not m["audio_url"] for m in mensajes):
        raise SystemExit("Algunas frases no se pudieron generar (revisa la key y el voice id).")


if __name__ == "__main__":
    asyncio.run(main())
