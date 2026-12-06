"""El corazón de Canal 0: construir_estado(eventos, ahora, lugares) es una FUNCIÓN PURA.

El estado nunca se guarda: se calcula recorriendo los eventos en orden (contrato §1 y §2).
No modifica sus argumentos ni toca la base, el reloj o la red.
"""
import importlib
from datetime import datetime

from . import geo

try:  # la spec 04 (estado/reglas.py) todavía puede no existir
    reglas = importlib.import_module("estado.reglas")
except ModuleNotFoundError as _e:
    if _e.name != "estado.reglas":
        raise  # reglas existe pero falla por dentro: no lo escondemos
    reglas = None

MAX_EVENTOS = 30


def _parse(t: str | None) -> datetime | None:
    if not t:
        return None
    try:
        return datetime.fromisoformat(t)
    except ValueError:
        return None


def _minutos(desde: datetime | None, ahora: datetime) -> float | None:
    if desde is None:
        return None
    return round(max(0.0, (ahora - desde).total_seconds() / 60), 1)


def _posicion(lugar_id: str | None, lugares: dict) -> tuple[float | None, float | None]:
    """(lat, lon) o (None, None). Un lugar_id sin coordenadas no rompe nada: avisa y sigue."""
    if not lugar_id:
        return (None, None)
    c = geo.coords(lugar_id, lugares)
    if c is None:
        print(f"[motor] aviso: lugar_id '{lugar_id}' sin coordenadas, se ignora la posición")
        return (None, None)
    return c


def construir_estado(eventos: list[dict], ahora: datetime, lugares: dict) -> dict:
    # 1. Unidades conocidas, todas "sin_reporte" hasta que hablen
    unidades = {
        u["id"]: {
            "id": u["id"],
            "nombre": u.get("nombre", u["id"]),
            "tipo": u.get("tipo"),
            "estado": "sin_reporte",
            "lugar_id": None,
            "lat": None,
            "lon": None,
            "ultimo_reporte": None,
            "min_sin_reporte": None,
            "alerta": None,
        }
        for u in lugares.get("unidades", [])
    }
    pedidos: list[dict] = []
    foco: dict | None = None
    personas: list[dict] = []
    decisiones: dict[str, str] = {}
    dist_descarte: dict[str, float] = {}  # distancia del fuego (m) cuando se descartó cada sugerencia
    n_pedido = 0
    n_persona = 0

    for ev in eventos:
        tipo = ev.get("tipo")
        emisor = ev.get("emisor")
        t = ev.get("t")
        lugar_id = ev.get("lugar_id")

        # 2. Reglas de cualquier evento de una unidad conocida
        u = unidades.get(str(emisor)) if emisor is not None else None
        if u is not None:
            if t:
                u["ultimo_reporte"] = t
            if lugar_id:
                lat, lon = _posicion(lugar_id, lugares)
                if lat is not None:
                    u["lugar_id"], u["lat"], u["lon"] = lugar_id, lat, lon
            if tipo == "en_ruta":
                u["estado"] = "en_ruta"
            elif tipo == "llegada":
                u["estado"] = "en_lugar"
            elif tipo == "retirada":
                u["estado"] = "retirada"
            elif u["estado"] == "sin_reporte":
                u["estado"] = "en_lugar"

        # 3. Pedido
        ped = ev.get("pedido")
        if ped:
            recurso = ped.get("recurso")
            if ped.get("estado") == "pendiente":
                n_pedido += 1
                pedidos.append({
                    "id": f"ped_{n_pedido}",
                    "emisor": emisor,
                    "recurso": recurso,
                    "lugar_id": ped.get("lugar_id") or lugar_id,
                    "estado": "pendiente",
                    "t": t,
                    "min_esperando": None,
                    "alerta": None,
                })
            elif ped.get("estado") == "atendido":
                # cierra el pendiente más antiguo del mismo recurso (los pedidos ya están en orden)
                for p in pedidos:
                    if p["estado"] == "pendiente" and p["recurso"] == recurso:
                        p["estado"] = "atendido"
                        p["t_atendido"] = t
                        break

        # 4. Fuego: un solo foco que cada reporte mueve
        fu = ev.get("fuego")
        if fu:
            nuevo_lugar = fu.get("lugar_id") or (foco["lugar_id"] if foco else None)
            if foco is None or nuevo_lugar != foco["lugar_id"]:
                hacia = fu.get("hacia")  # el foco se movió: la dirección vieja ya no vale
            else:
                hacia = fu.get("hacia") or foco["hacia"]
            lat, lon = _posicion(nuevo_lugar, lugares)
            hlat, hlon = _posicion(hacia, lugares)
            foco = {
                "id": "foco_1",
                "lugar_id": nuevo_lugar,
                "lat": lat,
                "lon": lon,
                "hacia": hacia,
                "hacia_lat": hlat,
                "hacia_lon": hlon,
                "intensidad": fu.get("intensidad") or (foco["intensidad"] if foco else "medio"),
                "t": t,
            }

        # 5. Personas en riesgo (una por lugar)
        pe = ev.get("personas")
        if pe:
            p_lugar = pe.get("lugar_id") or lugar_id
            if not any(p["lugar_id"] == p_lugar for p in personas):
                n_persona += 1
                lat, lon = _posicion(p_lugar, lugares)
                personas.append({
                    "id": f"per_{n_persona}",
                    "lugar_id": p_lugar,
                    "lat": lat,
                    "lon": lon,
                    "detalle": pe.get("detalle"),
                    "t": t,
                })

        # 6. Decisiones de la operadora (las usa estado/reglas.py)
        if tipo == "decision" and ev.get("decision"):
            d = ev["decision"]
            if d.get("sugerencia_id"):
                decisiones[d["sugerencia_id"]] = d.get("accion")
                if isinstance(d.get("distancia_m"), (int, float)):
                    dist_descarte[d["sugerencia_id"]] = d["distancia_m"]

    # 7. Cálculos que dependen de la hora
    for u in unidades.values():
        u["min_sin_reporte"] = _minutos(_parse(u["ultimo_reporte"]), ahora)
    for p in pedidos:
        if p["estado"] == "pendiente":
            p["min_esperando"] = _minutos(_parse(p["t"]), ahora)

    estado = {
        "reloj": ahora.isoformat(timespec="seconds"),
        "unidades": [u for u in unidades.values() if u["ultimo_reporte"] is not None or u["estado"] != "sin_reporte"],
        "focos": [foco] if foco else [],
        "pedidos": pedidos,
        "personas": personas,
        "alertas": [],
        "sugerencias": [],
        "eventos": list(reversed(eventos[-MAX_EVENTOS:])),
    }
    if reglas is not None:
        estado = reglas.aplicar(estado, decisiones, ahora, lugares, dist_descarte, list(reversed(eventos)))
    return estado
