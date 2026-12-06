"""Qué dice Central por radio. Reglas deterministas con plantillas (sin LLM).

Cada mensaje: {"texto", "para", "motivo", "audio_url"}. `texto` es lo que se ve en pantalla
("Central a 151"); al TTS va la versión hablada ("Central a ciento cincuenta y uno").
Solo los eventos con fuente "radio" disparan respuestas, así el agente nunca se contesta a sí mismo.
"""
import json
import math
import re

from . import config, tts

CONFIANZA_MIN = 0.6


def _lugares() -> dict:
    return json.loads((config.DATA / "lugares.json").read_text())


def _unidad(lug: dict, uid: str | None) -> dict | None:
    return next((u for u in lug["unidades"] if u["id"] == uid), None)


def _coords(lug: dict, lugar_id: str | None) -> tuple[float, float] | None:
    for clave in ("lugares", "grifos", "zonas_pobladas"):
        for x in lug.get(clave, []):
            if x["id"] == lugar_id:
                return x["lat"], x["lon"]
    return None


def _nombre_lugar(lug: dict, lugar_id: str | None) -> str:
    for clave in ("lugares", "zonas_pobladas", "grifos"):
        for x in lug.get(clave, []):
            if x["id"] == lugar_id:
                return x["nombre"]
    return "posición desconocida"


def _metros(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = 6371000.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _rumbo(origen: tuple[float, float], destino: tuple[float, float]) -> str:
    dn = (destino[0] - origen[0]) * 111320.0
    de = (destino[1] - origen[1]) * 111320.0 * math.cos(math.radians(origen[0]))
    if abs(dn) >= abs(de):
        return "norte" if dn >= 0 else "sur"
    return "oriente" if de >= 0 else "poniente"


async def _msg(texto: str, texto_tts: str, para: str, motivo: str) -> dict:
    return {"texto": texto, "para": para, "motivo": motivo, "audio_url": await tts.hablar(texto_tts)}


def _llamada(lug: dict, uid: str | None) -> tuple[str, str]:
    """-> (pantalla, hablado) para 'Central a ...'."""
    u = _unidad(lug, uid)
    if not u:
        return "Central a unidad que llama", "Central a unidad que llama"
    return f"Central a {uid}", f"Central a {u['habla']}"


async def _decir(lug, uid, cuerpo: str, motivo: str, antes: tuple[str, str] | None = None) -> dict:
    """Arma 'Central a {u}, <cuerpo>'. `antes` reemplaza el encabezado (p. ej. repetido para el silencio)."""
    pant, hab = antes or _llamada(lug, uid)
    return await _msg(f"{pant}{cuerpo}", f"{hab}{cuerpo}", uid or "todas", motivo)


def _unidades_en_texto(lug: dict, texto: str) -> list[str]:
    t = texto.lower()
    out = []
    for u in lug["unidades"]:
        if re.search(rf"(?<!\d){re.escape(u['id'])}(?!\d)", t) or any(a in t for a in u.get("alias", [])):
            out.append(u["id"])
    return out


async def _responder_pregunta(ev: dict, estado: dict, lug: dict) -> dict:
    emisor = ev.get("emisor")
    texto = (ev.get("texto_original") or "") + " " + (ev.get("detalle") or "")
    t = texto.lower()
    u_estado = next((u for u in estado.get("unidades", []) if u["id"] == emisor), None)

    if "grifo" in t:
        pos = _coords(lug, ev.get("lugar_id"))
        if not pos and u_estado and u_estado.get("lat") is not None:
            pos = (u_estado["lat"], u_estado["lon"])
        if pos:
            g = min(lug["grifos"], key=lambda g: _metros(pos, (g["lat"], g["lon"])))
            d = int(round(_metros(pos, (g["lat"], g["lon"])) / 10.0)) * 10
            r = _rumbo(pos, (g["lat"], g["lon"]))
            return await _decir(lug, emisor, f", conforme. Grifo más cercano en {g['nombre']}, {d} metros al {r} de su posición.", "respuesta")

    if "pedido" in t or "pendiente" in t:
        pend = [p for p in estado.get("pedidos", []) if p.get("estado") == "pendiente"]
        lista = ", ".join(f"{p['recurso']} de la {p['emisor']}" for p in pend) if pend else "ninguno"
        return await _decir(lug, emisor, f". Pedidos pendientes: {lista}.", "respuesta")

    otras = [x for x in _unidades_en_texto(lug, texto) if x != emisor]
    if otras:
        x = otras[0]
        ux = next((u for u in estado.get("unidades", []) if u["id"] == x), None)
        if ux and ux.get("ultimo_reporte"):
            n = int(round(ux.get("min_sin_reporte") or 0))
            cuerpo = f". La {x} reportó por última vez en {_nombre_lugar(lug, ux.get('lugar_id'))} hace {n} minutos."
        else:
            cuerpo = f". La {x} no ha reportado."
        pant, hab = _llamada(lug, emisor)
        hx = _unidad(lug, x)["habla"]
        return await _msg(pant + cuerpo, hab + cuerpo.replace(f"La {x}", f"La {hx}"), emisor or "todas", "respuesta")

    return await _decir(lug, emisor, ", conforme, consulta en curso.", "respuesta")


async def reaccionar_evento(ev: dict, estado: dict) -> list[dict]:
    if ev.get("fuente") != "radio":
        return []
    lug = _lugares()
    emisor = ev.get("emisor") if _unidad(lug, ev.get("emisor")) else None

    if (ev.get("confianza") if ev.get("confianza") is not None else 1.0) < CONFIANZA_MIN:
        if emisor:
            return [await _decir(lug, emisor, ", mensaje entrecortado. Repita lentamente su ubicación.", "repita")]
        return [await _decir(lug, None, ", mensaje entrecortado. Repita identificación.", "repita")]

    if ev.get("tipo") == "pregunta":
        return [await _responder_pregunta(ev, estado, lug)]

    ped = ev.get("pedido")
    if emisor and ped and ped.get("estado") == "pendiente":
        return [await _decir(lug, emisor, f", conforme, pedido de {ped['recurso']} recibido.", "respuesta")]
    return []


async def reaccionar_alerta(alerta: dict, estado: dict) -> list[dict]:
    if alerta.get("tipo") != "silencio":
        return []
    lug = _lugares()
    uid = alerta.get("ref")
    u = _unidad(lug, uid)
    if not u:
        return []
    ue = next((x for x in estado.get("unidades", []) if x["id"] == uid), None)
    if ue and ue.get("min_sin_reporte") is not None:
        n = int(round(ue["min_sin_reporte"]))
    else:
        m = re.search(r"(\d+)\s*min", alerta.get("texto", ""))
        n = int(m.group(1)) if m else 0
    cuerpo = f". Sin reporte hace {n} minutos. Indique ubicación y estado de su personal."
    return [await _msg(f"Central a {uid}… Central a {uid}{cuerpo}",
                       f"Central a {u['habla']}… Central a {u['habla']}{cuerpo}", uid, "silencio")]


async def anunciar_decision(sugerencia: dict) -> list[dict]:
    if sugerencia.get("estado") not in ("aprobada", "aprobar", "aprobado"):
        return []
    lug = _lugares()
    zona = next((z for z in lug["zonas_pobladas"] if z["id"] == sugerencia.get("zona_id")), None)
    if not zona:
        return []
    t = (f"Central a todas las unidades. Se solicitó a Senapred alerta de evacuación para {zona['nombre']}. "
         f"Punto de encuentro: {zona['punto_encuentro']}.")
    return [await _msg(t, t, "todas", "evacuacion")]
