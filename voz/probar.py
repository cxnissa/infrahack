"""CLI de prueba del pipeline de escucha.

  python -m voz.probar audio/clips/c01.wav [otro.wav ...]     # STT + LLM + normalización
  python -m voz.probar --texto "Ciento cincuenta y uno a Central. ..."
  opciones: --solo-stt  --sin-keyterms  --modelo scribe_v1  --perfil secundario
"""
import asyncio
import json
import sys
import time
from pathlib import Path

from .pipeline import procesar_clip, procesar_texto
from .stt import ErrorEscucha, transcribir


def _opcion(args: list[str], nombre: str):
    return args[args.index(nombre) + 1] if nombre in args else None


async def main(args: list[str]) -> None:
    perfil = _opcion(args, "--perfil") or "principal"
    modelo = _opcion(args, "--modelo")
    texto = _opcion(args, "--texto")
    valores = {modelo, texto, _opcion(args, "--perfil")} - {None}
    rutas = [a for a in args if not a.startswith("--") and a not in valores]

    if texto:
        t = {}
        t0 = time.perf_counter()
        ev = await procesar_texto(texto, None, perfil=perfil, tiempos=t)
        print(json.dumps(ev, ensure_ascii=False, indent=2))
        print(f"llm {t.get('llm', 0):.1f}s · total {time.perf_counter() - t0:.1f}s")
        return
    if not rutas:
        print(__doc__)
        return

    for ruta in rutas:
        print(f"\n=== {ruta}")
        if "--solo-stt" in args:
            t0 = time.perf_counter()
            try:
                r = await transcribir(ruta, keyterms="--sin-keyterms" not in args, modelo=modelo)
            except ErrorEscucha as e:
                print(f"ERROR: {e}")
                continue
            print(f"{r['modelo']} keyterms={r['keyterms']} conf={r['confianza_stt']} {time.perf_counter() - t0:.1f}s")
            print(r["texto"])
            continue
        t = {}
        t0 = time.perf_counter()
        ev = await procesar_clip(ruta, Path(ruta).stem, perfil=perfil, tiempos=t)
        total = time.perf_counter() - t0
        print(f"transcripción: {ev['texto_original']}")
        print(json.dumps({k: v for k, v in ev.items() if k != "texto_original"}, ensure_ascii=False, indent=2))
        print(f"stt {t.get('stt', 0):.1f}s · llm {t.get('llm', 0):.1f}s · total {total:.1f}s")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
