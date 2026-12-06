"""Cliente LLM compatible con OpenAI (Mistral / Velum) con dos perfiles.

  perfil "principal"   -> LLM_*   (extracción de cada clip)
  perfil "secundario"  -> LLM2_*  (comparación, respaldo, tareas largas)
"""
import asyncio
import json
import re
import time

import httpx

from . import config

_PERFILES = {
    "principal": lambda: (config.LLM_BASE_URL, config.LLM_API_KEY, config.LLM_MODEL, 15.0),
    # Velum razona antes de responder: su latencia varía de 1 a 30 s.
    "secundario": lambda: (config.LLM2_BASE_URL, config.LLM2_API_KEY, config.LLM2_MODEL, 30.0),
}
_sin_response_format: set[str] = set()  # perfiles cuyo endpoint rechazó response_format

_TIPOS = {
    "en_ruta": "la unidad va en camino",
    "llegada": "llegó al lugar",
    "ubicacion": "reporta dónde está",
    "pedido": "pide un recurso",
    "alerta_personas": "hay personas en riesgo",
    "avance_fuego": "el fuego se movió o creció",
    "confirmacion": "confirma algo (incluye 'recibido el agua')",
    "pregunta": "pregunta algo a Central",
    "retirada": "se retira",
    "otro": "no calza en nada o no se entiende",
}
TIPOS_VALIDOS = set(_TIPOS) | {"mensaje_agente", "decision"}


class ErrorLLM(Exception):
    pass


def _json_de_texto(s: str) -> dict:
    """Parsea JSON; si viene con texto alrededor, toma el primer bloque {...}."""
    s = (s or "").strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", s, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass
    raise ErrorLLM(f"el LLM no devolvió JSON válido: {s[:200]!r}")


async def completar(mensajes: list[dict], perfil: str = "principal", json_out: bool = True,
                    temperature: float = 0) -> str | dict:
    """Devuelve el texto de la respuesta, o un dict si json_out=True."""
    base, key, modelo, timeout = _PERFILES[perfil]()
    if not (base and key and modelo):
        raise ErrorLLM(f"perfil {perfil}: faltan variables en .env")
    if json_out and perfil in _sin_response_format:
        mensajes = mensajes + [{"role": "user", "content": "Responde SOLO con el JSON, sin texto adicional."}]

    cuerpo = {"model": modelo, "temperature": temperature, "messages": mensajes}
    if json_out and perfil not in _sin_response_format:
        cuerpo["response_format"] = {"type": "json_object"}

    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(f"{base}/chat/completions", json=cuerpo,
                             headers={"Authorization": f"Bearer {key}"})
            if r.status_code == 400 and "response_format" in cuerpo:
                _sin_response_format.add(perfil)  # este endpoint no lo acepta: reintentar sin él
                cuerpo.pop("response_format")
                cuerpo["messages"] = mensajes + [{"role": "user", "content": "Responde SOLO con el JSON, sin texto adicional."}]
                r = await c.post(f"{base}/chat/completions", json=cuerpo,
                                 headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError as e:
        raise ErrorLLM(f"{perfil}: {type(e).__name__}: {e}") from e
    if r.status_code != 200:
        raise ErrorLLM(f"{perfil}: HTTP {r.status_code}: {r.text[:300]}")

    texto = r.json()["choices"][0]["message"].get("content") or ""
    return _json_de_texto(texto) if json_out else texto


def _lista(items: list[dict], extra=None) -> str:
    out = []
    for it in items:
        partes = [it["id"], extra(it) if extra else it.get("nombre", "")]
        if it.get("alias"):
            partes.append("alias: " + ", ".join(it["alias"]))
        out.append("- " + " · ".join(p for p in partes if p))
    return "\n".join(out)


def _ejemplo(clip_id: str) -> str:
    claves = ["emisor", "receptor", "tipo", "lugar", "lugar_id", "detalle", "pedido", "fuego", "personas", "confianza"]
    for ev in json.loads((config.DATA / "eventos_ejemplo.json").read_text()):
        if ev.get("clip_id") == clip_id:
            e = {k: ev.get(k) for k in claves}
            e["confianza_llm"] = e.pop("confianza")
            return json.dumps(e, ensure_ascii=False)
    return "{}"


def construir_prompt(contexto: dict | None = None) -> str:
    lug = json.loads((config.DATA / "lugares.json").read_text())
    voc = json.loads((config.DATA / "vocabulario.json").read_text())
    ctx = ""
    if contexto:
        ctx = "\n## CONTEXTO ACTUAL (ayuda a desambiguar)\n" + json.dumps(contexto, ensure_ascii=False)
    reemplazos = {
        "{{TIPOS}}": "\n".join(f"- {k}: {v}" for k, v in _TIPOS.items()),
        "{{UNIDADES}}": _lista(lug["unidades"], lambda u: u["habla"]),
        "{{LUGARES}}": _lista(lug["lugares"]),
        "{{ZONAS}}": _lista(lug["zonas_pobladas"]),
        "{{CLAVES}}": "\n".join(f"- {k}: {v}" for k, v in voc.get("claves", {}).items()),
        "{{EJEMPLO_1}}": _ejemplo("c01"),
        "{{EJEMPLO_2}}": _ejemplo("c05"),
        "{{CONTEXTO}}": ctx,
    }
    prompt = (config.RAIZ / "voz" / "prompts" / "extraer.md").read_text()
    for k, v in reemplazos.items():
        prompt = prompt.replace(k, v)
    return prompt


LIMITE_PRINCIPAL_S = 6.0  # si el principal tarda más, se usa el secundario


async def extraer_evento(texto: str, contexto: dict | None = None, perfil: str = "principal",
                         respaldo: bool = True) -> dict:
    """Devuelve el JSON crudo del LLM (sin normalizar).

    Con perfil="principal" y respaldo=True: si falla o tarda más de 6 s, reintenta con el secundario.
    evaluar.py pasa respaldo=False para medir cada modelo por separado.
    """
    mensajes = [
        {"role": "system", "content": construir_prompt(contexto)},
        {"role": "user", "content": f'Mensaje: "{texto}"\nRespuesta:'},
    ]
    if perfil != "principal" or not respaldo:
        return await completar(mensajes, perfil, json_out=True)
    try:
        return await asyncio.wait_for(completar(mensajes, "principal", json_out=True), LIMITE_PRINCIPAL_S)
    except (ErrorLLM, asyncio.TimeoutError) as e:
        print(f"[llm] principal falló ({type(e).__name__}: {e}); usando secundario")
        return await completar(mensajes, "secundario", json_out=True)
