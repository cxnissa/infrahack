"""Caja negra (spec 07): arma el parte de la emergencia en Markdown desde los eventos guardados.

Todos los números del resumen se calculan de los eventos y del estado; nada se escribe a mano.
"""
from datetime import datetime

from . import config

TITULO_POR_DEFECTO = "Incendio forestal Rodelillo"
_FUENTES = {"radio": "radio", "agente": "agente", "operadora": "operadora"}


def _parse(t: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(t) if t else None
    except ValueError:
        return None


def _hora(t: str | None) -> str:
    d = _parse(t)
    return d.strftime("%H:%M") if d else "--:--"


def _celda(texto) -> str:
    """Una celda de tabla Markdown: sin saltos de línea ni barras que la rompan."""
    return str(texto or "").replace("|", "/").replace("\r", " ").replace("\n", " ").strip()


def _nombre_zona(zona_id: str, estado: dict, lugares: dict) -> str:
    for s in estado.get("sugerencias", []):
        if s.get("zona_id") == zona_id:
            return s.get("zona_nombre") or zona_id
    for z in lugares.get("zonas_pobladas", []):
        if z["id"] == zona_id:
            return z["nombre"]
    return zona_id


def _mensaje(ev: dict, estado: dict, lugares: dict) -> str:
    if ev.get("tipo") == "decision" and ev.get("decision"):
        d = ev["decision"]
        sug = str(d.get("sugerencia_id") or "")
        zona = _nombre_zona(sug.removeprefix("evac_"), estado, lugares) if sug.startswith("evac_") else sug
        verbo = "Aprueba" if d.get("accion") == "aprobar" else "Descarta"
        return f"{verbo} evacuación {zona}" if sug.startswith("evac_") else f"{verbo} {zona}"
    return ev.get("texto_original") or ev.get("detalle") or ""


def _evacuacion(eventos: list[dict], estado: dict, lugares: dict) -> list[str]:
    """Una línea por sugerencia de evacuación: cuándo se sugirió y qué decidió la operadora."""
    lineas = []
    for s in estado.get("sugerencias", []):
        zona = s.get("zona_nombre") or s["id"]
        # la sugerencia no guarda su hora: es la del primer evento que mandó el fuego hacia la zona
        t_sug = next((e["t"] for e in eventos
                      if (e.get("fuego") or {}).get("hacia") == s.get("zona_id")), None)
        t_dec = next((e["t"] for e in eventos
                      if (e.get("decision") or {}).get("sugerencia_id") == s["id"]), None)
        partes = [zona]
        if t_sug:
            partes.append(f"sugerida {_hora(t_sug)}")
        if s.get("estado") == "aprobada":
            partes.append(f"**aprobada por la operadora {_hora(t_dec)}**")
        elif s.get("estado") == "descartada":
            partes.append(f"**descartada por la operadora {_hora(t_dec)}**")
        else:
            partes.append("**pendiente de decisión**")
        lineas.append("- Evacuación: " + " · ".join(partes))
    return lineas or ["- Evacuación: no se sugirió"]


def _resumen(eventos: list[dict], estado: dict, lugares: dict) -> list[str]:
    unidades = sorted({str(e["emisor"]) for e in eventos
                       if e.get("fuente") == "radio" and e.get("emisor")})
    pedidos = estado.get("pedidos", [])
    atendidos = [p for p in pedidos if p["estado"] == "atendido"]
    pendientes = [p for p in pedidos if p["estado"] == "pendiente"]
    linea_ped = f"- Pedidos: {len(pedidos)} ({len(atendidos)} atendido{'' if len(atendidos) == 1 else 's'}, " \
                f"{len(pendientes)} pendiente{'' if len(pendientes) == 1 else 's'}"
    if pendientes:
        linea_ped += ": " + ", ".join(p["recurso"].capitalize() for p in pendientes)
    linea_ped += ")"
    esperas = []
    for p in atendidos:
        a, b = _parse(p.get("t")), _parse(p.get("t_atendido"))
        if a and b:
            esperas.append((p["recurso"], int((b - a).total_seconds() // 60)))
    if esperas:
        linea_ped += " · tiempo de respuesta: " + ", ".join(f"{r} {m} min" for r, m in esperas)

    silencios = [a for a in estado.get("alertas", []) if a.get("tipo") == "silencio"]
    linea_sil = f"- Alertas de silencio: {len(silencios)}"
    if silencios:
        linea_sil += " (" + "; ".join(a["texto"].replace(" sin reportar hace ", ", ") for a in silencios) + ")"

    radio = [e for e in eventos if e.get("fuente") == "radio"]
    no_entendidos = [e for e in radio if e.get("confianza") is not None and e["confianza"] < config.CONFIANZA_MIN]
    corregidos = [e for e in radio if e.get("corregido")]
    clips = ", ".join(e["clip_id"] for e in no_entendidos if e.get("clip_id"))
    linea_ne = f"- Mensajes no entendidos: {len(no_entendidos)}"
    if clips:
        linea_ne += f" ({clips})"
    linea_ne += f" · corregidos por la operadora: {len(corregidos)}"

    return [
        f"- Unidades: {', '.join(unidades) or 'ninguna'}",
        linea_ped,
        linea_sil,
        linea_ne,
        *_evacuacion(eventos, estado, lugares),
    ]


def generar_parte(eventos: list[dict], estado: dict, lugares: dict) -> str:
    """Parte de emergencia en Markdown. `eventos` = todos, en cualquier orden; se ordenan por hora."""
    orden = sorted(eventos, key=lambda e: e.get("t") or "")
    titulo = lugares.get("incidente") or TITULO_POR_DEFECTO
    ts = [e["t"] for e in orden if e.get("t")]
    rango = f" · hora simulada {_hora(ts[0])}–{_hora(ts[-1])}" if ts else ""
    fecha = ts[0][:10] if ts else ""

    out = [f"# Parte de emergencia · {titulo}",
           f"Generado por Canal 0 · {fecha}{rango}",
           "",
           "## Resumen",
           *_resumen(orden, estado, lugares),
           "",
           "## Línea de tiempo",
           "| Hora | Fuente | De → Para | Mensaje | Confianza |",
           "|---|---|---|---|---|"]
    for e in orden:
        fuente = _FUENTES.get(e.get("fuente"), e.get("fuente") or "")
        de_para = _celda(e.get("emisor")) + (f" → {_celda(e['receptor'])}" if e.get("receptor") else "")
        conf = f"{round(e['confianza'] * 100)}%" if e.get("fuente") == "radio" and e.get("confianza") is not None else "—"
        mensaje = _celda(_mensaje(e, estado, lugares))
        if e.get("corregido"):
            mensaje += " *(corregido por la operadora)*"
        out.append(f"| {_hora(e.get('t'))} | {fuente} | {de_para} | {mensaje} | {conf} |")
    if not orden:
        out.append("| — | — | — | Sin eventos registrados | — |")
    out += ["",
            "*Las transcripciones las generó una máquina y pueden tener errores. "
            "Las decisiones de evacuación las tomó una persona.*", ""]
    return "\n".join(out)
