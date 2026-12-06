"""Lo que usan el servidor y la voz (contrato §6). Todo síncrono; el estado se calcula en cada llamada."""
import json

from . import config, db, reloj
from .motor import construir_estado

_lugares_cache: dict | None = None
_alertas_vistas: set[str] = set()


def lugares() -> dict:
    """data/lugares.json, cargado una sola vez."""
    global _lugares_cache
    if _lugares_cache is None:
        _lugares_cache = json.loads(config.LUGARES_PATH.read_text(encoding="utf-8"))
    return _lugares_cache


def registrar_evento(ev: dict) -> dict:
    """Guarda el evento (id nuevo; `t` = hora simulada si no viene) y lo devuelve con su id."""
    ev = dict(ev)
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
    return db.actualizar(ev_id, {**ev, **cambios, "corregido": True})


def decidir_sugerencia(sug_id: str, accion: str) -> dict:
    """La operadora aprueba o descarta. Devuelve la sugerencia ya actualizada."""
    if accion not in ("aprobar", "descartar"):
        raise ValueError(f"acción inválida: {accion!r} (se espera 'aprobar' o 'descartar')")
    registrar_evento({
        "fuente": "operadora",
        "emisor": "Central",
        "receptor": None,
        "tipo": "decision",
        "detalle": f"operadora {'aprueba' if accion == 'aprobar' else 'descarta'} {sug_id}",
        "confianza": 1.0,
        "decision": {"sugerencia_id": sug_id, "accion": accion},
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
