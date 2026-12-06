"""Reglas de "notar lo que falta" (spec 04). Solo calculan: no envían nada ni hablan por radio.

aplicar() recibe el estado que arma el motor y llena `alertas`, `sugerencias` y el campo
`alerta` de unidades y pedidos. Los ids de las alertas son deterministas: la misma situación
produce el mismo id, y así el servidor sabe cuándo una alerta es realmente nueva.
"""
from datetime import datetime

from . import config, geo


def _silencio_de_unidades(estado: dict) -> None:
    """Regla 1: una unidad en el lugar que dejó de reportar.

    Solo `en_lugar`: una unidad en ruta, retirada o que no ha hablado no cuenta como silencio.
    Amarilla solo pinta la unidad en el mapa; roja además genera una alerta en la lista.
    El id lleva `ultimo_reporte`: si la unidad habla y se vuelve a callar, es una alerta nueva.
    """
    for u in estado["unidades"]:
        u["alerta"] = None
        if u["estado"] != "en_lugar" or u["min_sin_reporte"] is None:
            continue
        minutos = u["min_sin_reporte"]
        if minutos >= config.SILENCIO_ROJA_MIN:
            u["alerta"] = "roja"
            estado["alertas"].append({
                "id": f"silencio_{u['id']}_{u['ultimo_reporte']}",
                "tipo": "silencio",
                "nivel": "roja",
                "texto": f"{u['id']} sin reportar hace {int(minutos)} min",
                "ref": u["id"],
            })
        elif minutos >= config.SILENCIO_AMARILLA_MIN:
            u["alerta"] = "amarilla"


def _pedidos_sin_respuesta(estado: dict) -> None:
    """Regla 2: un pedido pendiente que lleva demasiado rato sin atenderse."""
    for p in estado["pedidos"]:
        p["alerta"] = None
        if p["estado"] != "pendiente" or p["min_esperando"] is None:
            continue
        if p["min_esperando"] >= config.PEDIDO_ROJA_MIN:
            p["alerta"] = "roja"
            estado["alertas"].append({
                "id": f"pedido_{p['id']}",
                "tipo": "pedido_sin_respuesta",
                "nivel": "roja",
                "texto": f"Pedido de {p['recurso']} de {p['emisor']} sin respuesta hace {int(p['min_esperando'])} min",
                "ref": p["id"],
            })


def _mensajes_no_entendidos(estado: dict, eventos: list[dict]) -> None:
    """Regla 3: el último mensaje de radio de cada unidad se entendió mal y nadie lo corrigió.

    Mira solo el evento MÁS RECIENTE de cada emisor. Por eso la alerta se apaga sola cuando la
    unidad vuelve a hablar claro, o cuando la operadora corrige el evento (`corregido`).
    (El "repita" por radio lo dispara la voz, spec 05; esto es solo el aviso en pantalla.)
    """
    vistos = set()
    for ev in eventos:  # del más nuevo al más antiguo (todos, no solo la ventana de 30 de la pantalla)
        if ev.get("fuente") != "radio":
            continue
        emisor = ev.get("emisor")
        if emisor in vistos:
            continue
        vistos.add(emisor)
        conf = ev.get("confianza")
        if conf is not None and conf < config.CONFIANZA_MIN and not ev.get("corregido") and ev.get("id"):
            estado["alertas"].append({
                "id": f"conf_{ev['id']}",
                "tipo": "baja_confianza",
                "nivel": "amarilla",
                "texto": f"No se entendió a {emisor or 'una unidad'} · revisar",
                "ref": ev["id"],
            })


def _evacuacion(estado: dict, decisiones: dict, lugares: dict, dist_descarte: dict) -> None:
    """Regla 4: fuego yendo hacia una zona poblada, o cerca de ella → SUGERIR evacuar.

    Nunca se envía sola: queda `pendiente` hasta que la operadora aprueba o descarta
    (esa decisión llega en `decisiones`, que el motor arma con los eventos `decision`).
    """
    focos = [f for f in estado["focos"] if f.get("lat") is not None]
    for zona in lugares.get("zonas_pobladas", []):
        # distancia del foco al borde de la zona (no a su centro), redondeada a 10 m
        dist = [max(0.0, geo.distancia_m(f["lat"], f["lon"], zona["lat"], zona["lon"]) - zona["radio_m"]) for f in focos]
        va_hacia = any(f.get("hacia") == zona["id"] for f in focos)
        if not focos or not (va_hacia or min(dist) <= config.EVAC_UMBRAL_M):
            continue
        d = int(round(min(dist) / 10) * 10)
        sug_id = f"evac_{zona['id']}"
        accion = decisiones.get(sug_id)
        est_sug = {"aprobar": "aprobada", "descartar": "descartada"}.get(accion, "pendiente")
        # una sugerencia descartada vuelve a aparecer si el fuego se acercó mucho más desde que se descartó
        d0 = dist_descarte.get(sug_id)
        if est_sug == "descartada" and d0 is not None and d <= d0 - config.EVAC_REAPARECE_M:
            est_sug = "pendiente"
        estado["sugerencias"].append({
            "id": sug_id,
            "tipo": "evacuacion",
            "zona_id": zona["id"],
            "zona_nombre": zona["nombre"],
            "distancia_m": d,
            "habitantes_aprox": zona.get("habitantes_aprox"),
            "estado": est_sug,
            "texto_borrador": (
                f"SOLICITUD SIMULADA a Senapred · Alerta de evacuación para {zona['nombre']}. Incendio forestal a {d} m. "
                f"Punto de encuentro: {zona.get('punto_encuentro', 'por definir')}."
            ),
        })
        if est_sug == "pendiente":
            texto = f"Fuego a {d} m de {zona['nombre']}: ¿pedir evacuación a Senapred?"
            if _hay_personas_en(zona, estado["personas"]):
                texto += " · con personas reportadas"
            estado["alertas"].append({
                "id": sug_id, "tipo": "evacuacion", "nivel": "roja", "texto": texto, "ref": sug_id,
            })


def _hay_personas_en(zona: dict, personas: list[dict]) -> bool:
    for p in personas:
        if p["lugar_id"] == zona["id"]:
            return True
        if p.get("lat") is not None and geo.distancia_m(p["lat"], p["lon"], zona["lat"], zona["lon"]) <= zona["radio_m"]:
            return True
    return False


def aplicar(estado: dict, decisiones: dict, ahora: datetime, lugares: dict,
            dist_descarte: dict | None = None, eventos: list[dict] | None = None) -> dict:
    """Llena alertas, sugerencias y `alerta` de unidades y pedidos. Modifica y devuelve `estado`.

    `dist_descarte`: sugerencia → distancia (m) del fuego cuando se descartó.
    `eventos`: todos los eventos del más nuevo al más antiguo (por defecto, los de `estado["eventos"]`).
    """
    estado["alertas"] = []
    estado["sugerencias"] = []
    _silencio_de_unidades(estado)
    _pedidos_sin_respuesta(estado)
    _mensajes_no_entendidos(estado, estado["eventos"] if eventos is None else eventos)
    _evacuacion(estado, decisiones, lugares, dist_descarte or {})
    return estado
