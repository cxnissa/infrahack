"""Reglas de "notar lo que falta" (spec 04). Solo calculan: no envían nada ni hablan por radio.

aplicar() recibe el estado que arma el motor y llena `alertas`, `sugerencias` y el campo
`alerta` de unidades y pedidos. Los ids de las alertas son deterministas: la misma situación
produce el mismo id, y así el servidor sabe cuándo una alerta es realmente nueva.
"""
from datetime import datetime

from . import config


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


def aplicar(estado: dict, decisiones: dict, ahora: datetime, lugares: dict) -> dict:
    """Llena alertas, sugerencias y `alerta` de unidades y pedidos. Modifica y devuelve `estado`."""
    estado["alertas"] = []
    estado["sugerencias"] = []
    _silencio_de_unidades(estado)
    _pedidos_sin_respuesta(estado)
    return estado
