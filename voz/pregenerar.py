"""Pre-genera (y deja en caché) el audio de todo lo que el agente dirá en la demo.

  python -m voz.pregenerar

Corre los eventos de data/eventos_ejemplo.json por el agente más el silencio de 151 y 141 (8 a 10 min) y la evacuación.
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
    # Tras la tecla S, 151 y 141 quedan en rojo; los minutos van en la frase, así que se cubren 8 a 10.
    for uid in ("151", "141"):
        for n in (8, 9, 10):
            est = {**ESTADO, "unidades": [{"id": uid, "min_sin_reporte": float(n)}]}
            mensajes += await agente.reaccionar_alerta(
                {"tipo": "silencio", "ref": uid, "texto": f"{uid} sin reportar hace {n} min"}, est)
    mensajes += await agente.anunciar_decision({"zona_id": "villa_alto_aromos", "estado": "aprobada"})
    for m in mensajes:
        print("OK " if m["audio_url"] else "SIN AUDIO", m["motivo"], "|", m["texto"])
    if any(not m["audio_url"] for m in mensajes):
        raise SystemExit("Algunas frases no se pudieron generar (revisa la key y el voice id).")


if __name__ == "__main__":
    asyncio.run(main())
