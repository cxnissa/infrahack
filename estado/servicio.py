"""Lo que usan el servidor y la voz (contrato §6). Todo síncrono; el estado se calcula en cada llamada."""
import json

from . import config, db, reloj
from .motor import construir_estado, reglas

_lugares_cache: dict | None = None
_alertas_vistas: set[str] = set()


def lugares() -> dict:
    """data/lugares.json, cargado una sola vez."""
    global _lugares_cache
    if _lugares_cache is None:
        _lugares_cache = json.loads(config.LUGARES_PATH.read_text(encoding="utf-8"))
    return _lugares_cache


_SUBOBJETOS = ("pedido", "fuego", "personas", "decision")


def _normalizar(ev: dict) -> dict:
    """Un evento mal formado haría fallar construir_estado en cada recálculo: lo dejamos sano al guardar.

    Pedido, fuego, personas y decisión deben ser objetos (un string como "agua" se descarta);
    la confianza, un número entre 0 y 1; los textos de identificación, strings.
    """
    ev = dict(ev)
    for k in _SUBOBJETOS:
        if not isinstance(ev.get(k), dict):
            ev[k] = None
    c = ev.get("confianza")
    if isinstance(c, bool) or not isinstance(c, (int, float)):
        ev["confianza"] = None
    else:
        ev["confianza"] = min(1.0, max(0.0, float(c)))
    for k in ("emisor", "receptor", "tipo", "lugar", "lugar_id", "t"):
        if ev.get(k) is not None and not isinstance(ev[k], str):
            ev[k] = str(ev[k])
    return ev


def registrar_evento(ev: dict) -> dict:
    """Guarda el evento (id nuevo; `t` = hora simulada si no viene) y lo devuelve con su id."""
    ev = _normalizar(ev)
    ev.pop("id", None)  # el id lo pone la base
    if not ev.get("t"):
        ev["t"] = reloj.ahora().isoformat(timespec="seconds")
    return db.guardar(ev)


def estado_actual() -> dict:
    return construir_estado(db.listar(), reloj.ahora(), lugares())


def corregir_evento(ev_id: str, cambios: dict) -> dict:
    """Mezcla `cambios` en el evento y lo marca corregido. KeyError si el id no existe."""
    ev = db.obtener(ev_id)
    if ev is None:
        raise KeyError(ev_id)
    cambios = {k: v for k, v in cambios.items() if k != "id"}
    return db.actualizar(ev_id, _normalizar({**ev, **cambios, "corregido": True}))


def decidir_sugerencia(sug_id: str, accion: str) -> dict:
    """La operadora aprueba o descarta. Devuelve la sugerencia ya actualizada.

    KeyError si la sugerencia no existe; ValueError si la acción es inválida o la sugerencia ya no
    está pendiente (así un doble clic no repite el anuncio por radio).
    """
    if accion not in ("aprobar", "descartar"):
        raise ValueError(f"acción inválida: {accion!r} (se espera 'aprobar' o 'descartar')")
    sug = None
    if reglas is not None:  # sin reglas no hay sugerencias que comprobar
        sug = next((s for s in estado_actual()["sugerencias"] if s["id"] == sug_id), None)
        if sug is None:
            raise KeyError(sug_id)
        if sug["estado"] != "pendiente":
            raise ValueError(f"la sugerencia {sug_id} ya está {sug['estado']}")
    registrar_evento({
        "fuente": "operadora",
        "emisor": "Central",
        "receptor": None,
        "tipo": "decision",
        "detalle": f"operadora {'aprueba' if accion == 'aprobar' else 'descarta'} {sug_id}",
        "confianza": 1.0,
        "decision": {"sugerencia_id": sug_id, "accion": accion,
                     "distancia_m": sug.get("distancia_m") if sug else None},
        "corregido": False,
    })
    for s in estado_actual()["sugerencias"]:
        if s["id"] == sug_id:
            return s
    # Sin sugerencia con ese id (p. ej. aún no existe estado/reglas.py): devolvemos lo mínimo
    return {"id": sug_id, "estado": "aprobada" if accion == "aprobar" else "descartada"}


def alertas_nuevas() -> list[dict]:
    """Alertas que no existían en la llamada anterior (los ids son deterministas)."""
    nuevas = [a for a in estado_actual()["alertas"] if a["id"] not in _alertas_vistas]
    _alertas_vistas.update(a["id"] for a in nuevas)
    return nuevas


def reset() -> None:
    db.borrar_todo()
    reloj.reiniciar()
    _alertas_vistas.clear()
