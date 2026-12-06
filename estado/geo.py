"""Geografía mínima: distancia entre puntos y búsqueda de coordenadas por id."""
from math import asin, cos, radians, sin, sqrt

RADIO_TIERRA_M = 6_371_000


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros entre dos puntos (haversine)."""
    p1, p2 = radians(lat1), radians(lat2)
    dp = p2 - p1
    dl = radians(lon2 - lon1)
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_M * asin(sqrt(a))


def coords(lugar_id: str | None, lugares: dict) -> tuple[float, float] | None:
    """(lat, lon) de un id de lugares, grifos o zonas_pobladas. None si no existe o no tiene coordenadas."""
    if not lugar_id:
        return None
    for grupo in ("lugares", "grifos", "zonas_pobladas"):
        for p in lugares.get(grupo, []):
            if p.get("id") == lugar_id:
                if p.get("lat") is None or p.get("lon") is None:
                    return None
                return (p["lat"], p["lon"])
    return None
