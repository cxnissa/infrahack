"""Corre todos los clips del guion y compara con lo esperado.

  python -m voz.evaluar                 # STT real + LLM principal
  python -m voz.evaluar --comparar      # mismo texto con LLM principal y secundario
  python -m voz.evaluar --texto         # sin STT: usa texto_esperado del guion (aísla el LLM)
  python -m voz.evaluar --dir audio/clips_limpios   # otra carpeta de clips
  python -m voz.evaluar --repetir 3     # repite la extracción (el LLM puede variar)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

from . import config
from .normalizar import normalizar
from .llm import extraer_evento, ErrorLLM
from .pipeline import lugares
from .stt import ErrorEscucha, transcribir

CONFIANZA_MIN = 0.6


def _opcion(args, nombre, defecto=None):
    return args[args.index(nombre) + 1] if nombre in args else defecto


def _comparar(ev: dict, esp: dict) -> dict:
    """-> {'emisor': bool, 'tipo': bool, 'lugar': bool, 'conf': bool|None}"""
    r = {
        "emisor": ev["emisor"] == esp.get("emisor"),
        "tipo": ev["tipo"] == esp.get("tipo"),
        "lugar": ev["lugar_id"] == esp.get("lugar_id"),
        "extra": True,
    }
    if "fuego_hacia" in esp:
        r["extra"] &= bool(ev["fuego"]) and ev["fuego"]["hacia"] == esp["fuego_hacia"]
    if "pedido" in esp:
        r["extra"] &= bool(ev["pedido"]) and ev["pedido"]["recurso"] == esp["pedido"]
    if "pedido_atendido" in esp:
        r["extra"] &= bool(ev["pedido"]) and ev["pedido"]["recurso"] == esp["pedido_atendido"] and ev["pedido"]["estado"] == "atendido"
    if "personas" in esp:
        r["extra"] &= bool(ev["personas"]) and ev["personas"]["lugar_id"] == esp["personas"]
    r["conf"] = ev["confianza"] <= esp["confianza_max"] if "confianza_max" in esp else None
    return r


async def _extraer(texto, conf_stt, perfil, lug):
    t0 = time.perf_counter()
    try:
        crudo = await extraer_evento(texto, None, perfil=perfil, respaldo=False)
        ev = normalizar(crudo, texto, conf_stt, lug)
    except (ErrorLLM, Exception) as e:  # noqa: BLE001
        ev = {"emisor": None, "tipo": "otro", "lugar_id": None, "pedido": None, "fuego": None,
              "personas": None, "confianza": 0.0, "detalle": f"ERROR {e}"}
    return ev, time.perf_counter() - t0


def _marca(b):
    return "—" if b is None else ("✓" if b else "✗")


async def main(args: list[str]) -> None:
    carpeta = Path(_opcion(args, "--dir", "audio/clips"))
    repetir = int(_opcion(args, "--repetir", "1"))
    perfiles = ["principal", "secundario"] if "--comparar" in args else [_opcion(args, "--perfil", "principal")]
    solo_texto = "--texto" in args
    lug = lugares()
    pasos = [p for p in json.loads((config.DATA / "guion.json").read_text())["pasos"] if p.get("clip_id")]

    # 1) transcribir una sola vez (en paralelo)
    async def transcribe(p):
        if solo_texto:
            return p["texto_esperado"], 0.9, 0.0
        t0 = time.perf_counter()
        try:
            r = await transcribir(str(carpeta / f"{p['clip_id']}.wav"))
            return r["texto"], r["confianza_stt"], time.perf_counter() - t0
        except ErrorEscucha as e:
            return "", 0.0, time.perf_counter() - t0
    textos = await asyncio.gather(*[transcribe(p) for p in pasos])

    # 2) extraer con cada perfil (secuencial por perfil para medir latencia limpia)
    res = {pf: [] for pf in perfiles}
    for pf in perfiles:
        for p, (txt, cstt, _) in zip(pasos, textos):
            for _ in range(repetir):
                ev, seg = await _extraer(txt, cstt, pf, lug)
                res[pf].append((p, ev, seg, _comparar(ev, p["esperado"]), txt))

    # 3) tabla
    fuente = "texto_esperado del guion" if solo_texto else str(carpeta)
    print(f"Fuente: {fuente} · repeticiones: {repetir}\n")
    for pf in perfiles:
        print(f"== LLM {pf}")
        print(f"{'clip':5}| emisor | tipo | lugar | extra | confianza | seg  | detalle")
        ok_el = n = 0
        segs = []
        for p, ev, seg, c, txt in res[pf]:
            n += 1
            ok_el += c["emisor"] and c["lugar"]
            segs.append(seg)
            print(f"{p['clip_id']:5}|   {_marca(c['emisor'])}    |  {_marca(c['tipo'])}   |   {_marca(c['lugar'])}   |   {_marca(c['extra'])}   | {ev['confianza']:.2f} {_marca(c['conf']):>2}   | {seg:3.1f}  | {ev['emisor']}/{ev['tipo']}/{ev['lugar_id']}")
        tipo_ok = sum(c["tipo"] for _, _, _, c, _ in res[pf])
        c04 = [(ev, c) for p, ev, _, c, _ in res[pf] if p["clip_id"] == "c04"]
        print(f"emisor+lugar OK: {ok_el}/{n} · tipo OK: {tipo_ok}/{n} · {sum(segs)/len(segs):.1f} s/LLM en promedio")
        if c04:
            print(f"c04 confianza < {CONFIANZA_MIN}: {'sí' if all(ev['confianza'] < CONFIANZA_MIN for ev, _ in c04) else 'NO'}")
        print()
    if not solo_texto:
        print("Transcripciones:")
        for p, (txt, cstt, seg) in zip(pasos, textos):
            print(f"  {p['clip_id']} (stt {cstt:.2f}, {seg:.1f}s): {txt}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
