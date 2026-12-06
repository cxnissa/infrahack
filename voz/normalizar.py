"""Corrige la salida cruda del LLM contra listas cerradas y calcula la confianza final."""
import re
import unicodedata

from rapidfuzz import fuzz, process

from .llm import TIPOS_VALIDOS

UMBRAL_EMISOR = 75
UMBRAL_LUGAR = 70
TIPOS_CON_LUGAR = {"llegada", "ubicacion", "avance_fuego"}
RECURSOS = {"agua", "refuerzo", "ambulancia", "carabineros", "otro"}
INTENSIDADES = {"bajo", "medio", "alto"}
_NUM = {"0": "cero", "1": "uno", "2": "dos", "3": "tres", "4": "cuatro", "5": "cinco",
        "6": "seis", "7": "siete", "8": "ocho", "9": "nueve"}


def _limpiar(s: str) -> str:
    """minúsculas, sin tildes, dígitos sueltos -> palabras ("pasaje 5" == "pasaje cinco")."""
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"\b(\d)\b", lambda m: _NUM[m.group(1)], s)
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def _fuzzy(texto, opciones: dict[str, str], umbral: int):
    """opciones: {frase: id}. -> (id, score) o (None, 0)."""
    if not texto:
        return None, 0
    claves = {_limpiar(f): i for f, i in opciones.items()}
    r = process.extractOne(_limpiar(texto), list(claves), scorer=fuzz.token_sort_ratio, score_cutoff=umbral)
    return (claves[r[0]], r[1]) if r else (None, 0)


def _opciones_unidades(lugares: dict) -> dict:
    o = {}
    for u in lugares["unidades"]:
        for f in [u["id"], u.get("habla", ""), *u.get("alias", [])]:
            if f:
                o[f] = u["id"]
    return o


def _opciones_lugares(lugares: dict, zonas=True, grifos=True) -> dict:
    o = {}
    grupos = [lugares["lugares"]] + ([lugares.get("zonas_pobladas", [])] if zonas else []) \
        + ([lugares.get("grifos", [])] if grifos else [])
    for g in grupos:
        for x in g:
            for f in [x["nombre"], *x.get("alias", [])]:
                o[f] = x["id"]
    return o


def _emisor(valor, texto: str, lugares: dict):
    """-> (id|None, score_fuzzy|None). score None = no hubo que corregir."""
    ids = {u["id"] for u in lugares["unidades"]}
    if valor is None or str(valor).strip() == "":
        return None, None
    v = str(valor).strip()
    if v in ids:
        return v, None
    if v.lower() == "central":
        return "Central", None
    m = re.fullmatch(r"(\d+)\s*y\s*(\d+)", v)  # "150 y 1" -> 151
    if m and str(int(m.group(1)) + int(m.group(2))) in ids:
        return str(int(m.group(1)) + int(m.group(2))), 90
    # algunos LLM devuelven la frase completa ("Ciento cincuenta y uno a Central")
    id_, score = _fuzzy(v, _opciones_unidades(lugares), UMBRAL_EMISOR)
    if id_:
        return id_, score
    # último intento: el saludo inicial del texto original ("<unidad> a Central")
    saludo = re.split(r"\ba\s+central\b", texto, flags=re.I)[0]
    id_, score = _fuzzy(saludo, _opciones_unidades(lugares), UMBRAL_EMISOR)
    return (id_, score) if id_ else (None, None)


def _lugar(valor, texto_lugar, lugares: dict, zonas=True):
    """-> (id|None, score|None)."""
    validos = {x["id"] for g in ("lugares", "zonas_pobladas", "grifos") for x in lugares.get(g, [])}
    if valor is not None and str(valor) in validos:
        return str(valor), None
    for candidato in (texto_lugar, valor):
        if candidato:
            id_, score = _fuzzy(str(candidato), _opciones_lugares(lugares, zonas), UMBRAL_LUGAR)
            if id_:
                return id_, score
    return None, None


def normalizar(crudo: dict, texto: str, confianza_stt: float, lugares: dict) -> dict:
    scores = []  # scores de fuzzy aplicados

    emisor, s = _emisor(crudo.get("emisor"), texto, lugares)
    if s is not None:
        scores.append(s)

    lugar_id, s = _lugar(crudo.get("lugar_id"), crudo.get("lugar"), lugares)
    if s is not None:
        scores.append(s)

    tipo = str(crudo.get("tipo") or "otro").strip()
    if tipo not in TIPOS_VALIDOS or tipo in ("mensaje_agente", "decision"):
        tipo = "otro"

    pedido = crudo.get("pedido")
    if isinstance(pedido, dict):
        recurso = _limpiar(pedido.get("recurso", ""))
        pedido = {"recurso": recurso if recurso in RECURSOS else "otro",
                  "estado": "atendido" if pedido.get("estado") == "atendido" else "pendiente"}
    else:
        pedido = None

    fuego = crudo.get("fuego")
    if isinstance(fuego, dict):
        f_id, s1 = _lugar(fuego.get("lugar_id"), None, lugares)
        hacia, s2 = _lugar(fuego.get("hacia"), None, lugares)
        scores += [x for x in (s1, s2) if x is not None]
        fuego = {"lugar_id": f_id, "hacia": hacia,
                 "intensidad": fuego.get("intensidad") if fuego.get("intensidad") in INTENSIDADES else "medio"}
        if not f_id and not hacia:
            fuego = None
    else:
        fuego = None

    personas = crudo.get("personas")
    if isinstance(personas, dict):
        p_id, s1 = _lugar(personas.get("lugar_id"), None, lugares)
        if s1 is not None:
            scores.append(s1)
        personas = {"lugar_id": p_id, "detalle": str(personas.get("detalle") or "")}
        if not p_id:
            personas = None
    else:
        personas = None

    try:
        conf_llm = float(crudo.get("confianza_llm", crudo.get("confianza", 0.8)))
    except (TypeError, ValueError):
        conf_llm = 0.5
    conf = min(float(confianza_stt), max(0.0, min(1.0, conf_llm)))
    if emisor is None:
        conf *= 0.5
    if tipo in TIPOS_CON_LUGAR and lugar_id is None:
        conf *= 0.7
    if scores:
        conf *= min(scores) / 100

    return {
        "t": None,
        "fuente": "radio",
        "emisor": emisor,
        "receptor": crudo.get("receptor") or "Central",
        "tipo": tipo,
        "lugar": crudo.get("lugar"),
        "lugar_id": lugar_id,
        "detalle": crudo.get("detalle") or "",
        "pedido": pedido,
        "fuego": fuego,
        "personas": personas,
        "confianza": round(conf, 3),
        "texto_original": texto,
        "clip_id": None,
        "audio_url": None,
        "decision": None,
        "corregido": False,
    }
