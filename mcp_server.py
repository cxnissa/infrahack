"""Servidor MCP de Canal 0 (spec 06). Solo lectura, transporte stdio.

Consulta la API HTTP del servidor web (una sola fuente de verdad) y devuelve
texto en español legible, con horas en HH:MM.
"""
import json
import os
from datetime import datetime
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

BASE_URL = os.getenv("CANAL0_URL", "http://localhost:8000").rstrip("/")
SIN_SERVIDOR = "El servidor de Canal 0 no está corriendo en localhost:8000"

mcp = FastMCP("canal0")


# ---------- acceso a la API ----------

class SinServidor(Exception):
    pass


def _get(ruta: str):
    try:
        r = httpx.get(f"{BASE_URL}{ruta}", timeout=5)
        r.raise_for_status()
        return r.json()
    except (httpx.TransportError, httpx.HTTPStatusError, ValueError) as e:
        raise SinServidor(str(e))


def _nombres_lugares() -> dict:
    try:
        ruta = Path(__file__).parent / "data" / "lugares.json"
        datos = json.loads(ruta.read_text())
        return {l["id"]: l["nombre"] for k in ("lugares", "zonas_pobladas", "grifos")
                for l in datos.get(k, []) if "nombre" in l}
    except Exception:
        return {}


def _lugar(lugar_id) -> str:
    if not lugar_id:
        return "lugar no informado"
    return _nombres_lugares().get(lugar_id, lugar_id)


def _hora(iso) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except (TypeError, ValueError):
        return "--:--"


def _min(valor) -> str:
    return f"{int(round(valor or 0))} min"


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


# ---------- formato ----------

def _fmt_estado(e: dict) -> str:
    L = [f"Emergencia a las {_hora(e.get('reloj'))} (hora simulada)."]

    focos = e.get("focos") or []
    if focos:
        for f in focos:
            hacia = f" avanzando hacia {_lugar(f['hacia'])}" if f.get("hacia") else ""
            L.append(f"Foco de fuego en {_lugar(f.get('lugar_id'))}{hacia}, "
                     f"intensidad {f.get('intensidad', 'desconocida')}.")
    else:
        L.append("No hay focos de fuego registrados.")

    unidades = e.get("unidades") or []
    if unidades:
        L.append("Unidades:")
        for u in unidades:
            linea = f"- {u['id']} ({u.get('estado', '?')}"
            if u.get("lugar_id"):
                linea += f" en {_lugar(u['lugar_id'])}"
            linea += ")"
            if u.get("ultimo_reporte"):
                linea += (f", último reporte {_hora(u['ultimo_reporte'])}, "
                          f"{_min(u.get('min_sin_reporte'))} sin reportar")
            if u.get("alerta"):
                linea += f" [alerta {u['alerta']}]"
            L.append(linea)
    else:
        L.append("No hay unidades registradas.")

    pend = [p for p in e.get("pedidos") or [] if p.get("estado") == "pendiente"]
    L.append(f"Pedidos pendientes: {len(pend)}.")

    personas = e.get("personas") or []
    if personas:
        L.append(f"Personas en riesgo: {len(personas)}. " + "; ".join(
            f"{_lugar(p.get('lugar_id'))} ({p.get('detalle', '')})" for p in personas))

    rojas = [a for a in e.get("alertas") or [] if a.get("nivel") == "roja"]
    if rojas:
        L.append(f"Alertas rojas ({len(rojas)}):")
        L += [f"- {a['texto']}" for a in rojas]
    else:
        L.append("Alertas rojas: ninguna.")

    sug = [s for s in e.get("sugerencias") or [] if s.get("estado") == "pendiente"]
    L.append(f"Sugerencias de evacuación pendientes de aprobación: {len(sug)}.")
    return "\n".join(L)


def _fmt_pedidos(e: dict) -> str:
    pend = [p for p in e.get("pedidos") or [] if p.get("estado") == "pendiente"]
    if not pend:
        return "No hay pedidos pendientes."
    L = [f"{_plural(len(pend), 'pedido pendiente', 'pedidos pendientes')}:"]
    for p in pend:
        L.append(f"- {p.get('recurso', 'recurso')} pedido por {p.get('emisor') or 'emisor desconocido'} "
                 f"en {_lugar(p.get('lugar_id'))}, hace {_min(p.get('min_esperando'))} "
                 f"(desde las {_hora(p.get('t'))})"
                 + (" [alerta roja]" if p.get("alerta") == "roja" else ""))
    return "\n".join(L)


def _fmt_sin_reporte(e: dict, minutos: int) -> str:
    lista = [u for u in e.get("unidades") or []
             if u.get("estado") == "en_lugar" and (u.get("min_sin_reporte") or 0) >= minutos]
    if not lista:
        return f"Ninguna unidad en el lugar lleva {minutos} min o más sin reportar."
    L = [f"Unidades en el lugar sin reportar hace {minutos} min o más:"]
    for u in sorted(lista, key=lambda u: -(u.get("min_sin_reporte") or 0)):
        L.append(f"- {u['id']} en {_lugar(u.get('lugar_id'))}: {_min(u.get('min_sin_reporte'))} "
                 f"sin reportar (último reporte {_hora(u.get('ultimo_reporte'))})")
    return "\n".join(L)


def _fmt_evento(ev: dict) -> str:
    emisor = ev.get("emisor") or "?"
    receptor = ev.get("receptor") or "—"
    if ev.get("fuente") == "agente":  # en el agente, `detalle` es solo el motivo ("silencio"); lo dicho está en texto_original
        texto = ev.get("texto_original") or ev.get("detalle") or ev.get("tipo", "")
    else:
        texto = ev.get("detalle") or ev.get("texto_original") or ev.get("tipo", "")
    if len(texto) > 120:
        texto = texto[:117].rstrip() + "..."
    return f"{_hora(ev.get('t'))} · {emisor} → {receptor} · {texto}"


def _fmt_sugerencias(e: dict) -> str:
    sug = [s for s in e.get("sugerencias") or [] if s.get("estado") == "pendiente"]
    if not sug:
        return ("No hay sugerencias de evacuación pendientes. El sistema las genera solo cuando "
                "el fuego se acerca a una zona poblada; que no haya ninguna no significa que se "
                "haya perdido un pedido de evacuación. Solo la operadora puede aprobar o descartar.")
    L = [f"{_plural(len(sug), 'sugerencia pendiente', 'sugerencias pendientes')} de aprobación:"]
    for s in sug:
        L.append(f"- Pedir a Senapred evacuación de {_lugar(s.get('zona_id'))} (fuego a {s.get('distancia_m', '?')} m). "
                 f"Borrador: {s.get('texto_borrador', '')}")
    L.append("Solo la operadora puede aprobar o descartar estas sugerencias; "
             "este servidor es de solo lectura y un agente no puede evacuar.")
    return "\n".join(L)


# ---------- herramientas ----------

@mcp.tool()
def estado_emergencia() -> str:
    """Resumen general de la emergencia en curso: hora simulada, foco de fuego
    (lugar, hacia dónde avanza, intensidad), unidades con su estado y minutos sin
    reporte, cantidad de pedidos pendientes, alertas rojas y sugerencias de
    evacuación pendientes. Úsala para preguntas generales como "¿cómo va la emergencia?"."""
    try:
        return _fmt_estado(_get("/api/estado"))
    except SinServidor:
        return SIN_SERVIDOR


@mcp.tool()
def pedidos_pendientes() -> str:
    """Lista los pedidos de recursos (agua, refuerzo, ambulancia, carabineros)
    que aún no han sido atendidos: qué se pidió, quién, dónde y hace cuántos minutos.
    Úsala para "¿qué pedidos siguen pendientes?"."""
    try:
        return _fmt_pedidos(_get("/api/estado"))
    except SinServidor:
        return SIN_SERVIDOR


@mcp.tool()
def unidades_sin_reporte(minutos: int = 5) -> str:
    """Lista las unidades (carros de bomberos) que están en el lugar y llevan
    `minutos` o más sin reportar por radio. Por defecto 5 minutos. Úsala para
    "¿hay alguna unidad que no haya reportado?"."""
    try:
        return _fmt_sin_reporte(_get("/api/estado"), minutos)
    except SinServidor:
        return SIN_SERVIDOR


@mcp.tool()
def linea_de_tiempo(ultimos_minutos: int | None = None) -> str:
    """Línea de tiempo de la emergencia: los mensajes de radio y decisiones en
    orden, con formato "HH:MM · emisor → receptor · texto". Si se indica
    `ultimos_minutos`, solo muestra esa ventana (medida contra la hora simulada).
    Úsala para pedir un resumen de lo que ha pasado."""
    try:
        datos = _get("/api/linea_de_tiempo")
        eventos = datos.get("eventos", []) if isinstance(datos, dict) else datos
        if ultimos_minutos is not None:
            ahora = datetime.fromisoformat(_get("/api/estado")["reloj"])
            eventos = [ev for ev in eventos
                       if (ahora - datetime.fromisoformat(ev["t"])).total_seconds()
                       <= ultimos_minutos * 60]
        if not eventos:
            return "No hay eventos en la línea de tiempo" + (
                f" de los últimos {ultimos_minutos} min." if ultimos_minutos is not None else ".")
        eventos = sorted(eventos, key=lambda ev: ev.get("t", ""))
        return "\n".join(_fmt_evento(ev) for ev in eventos)
    except SinServidor:
        return SIN_SERVIDOR


@mcp.tool()
def sugerencias_pendientes() -> str:
    """Lista las sugerencias de evacuación que esperan aprobación humana. Esta
    herramienta es solo de lectura: únicamente la operadora puede aprobarlas o
    descartarlas; un agente no puede evacuar. Úsala para "¿hay que evacuar a alguien?"."""
    try:
        return _fmt_sugerencias(_get("/api/estado"))
    except SinServidor:
        return SIN_SERVIDOR


if __name__ == "__main__":
    mcp.run(transport="stdio")
