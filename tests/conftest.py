"""Lugares de prueba con coordenadas inventadas pero coherentes (contrato §3).

Se arman con desplazamientos en metros respecto de un origen, así las distancias
que exige la spec 02 se cumplen por construcción:
- pasaje_5 a ~350 m del centro de villa_alto_aromos (radio 120 m)
- quebrada_peumo a ~600 m de la villa
- grifo_2 a ~60 m de acacias_p3; los otros grifos a más de 300 m
"""
import json
from math import cos, radians
from pathlib import Path

import pytest

ORIGEN = (-33.06, -71.57)  # centro de la villa
M_POR_GRADO_LAT = 111_195


def pt(dx_m: float, dy_m: float) -> dict:
    """dx hacia el este, dy hacia el norte, en metros desde ORIGEN."""
    lat = ORIGEN[0] + dy_m / M_POR_GRADO_LAT
    lon = ORIGEN[1] + dx_m / (M_POR_GRADO_LAT * cos(radians(ORIGEN[0])))
    return {"lat": round(lat, 6), "lon": round(lon, 6)}


@pytest.fixture
def lugares() -> dict:
    return {
        "centro": [ORIGEN[0], ORIGEN[1]],
        "zoom": 16,
        "lugares": [
            {"id": "quebrada_peumo", "nombre": "Quebrada El Peumo", "tipo": "quebrada", **pt(-300, -520)},
            {"id": "aromos_p5", "nombre": "Los Aromos con Pasaje 5", "tipo": "cruce", **pt(-250, -380)},
            {"id": "pasaje_5", "nombre": "Pasaje 5", "tipo": "calle", **pt(-100, -335)},
            {"id": "aromos_acacias", "nombre": "Los Aromos con Las Acacias", "tipo": "cruce", **pt(-450, -250)},
            {"id": "acacias_p3", "nombre": "Las Acacias con Pasaje 3", "tipo": "cruce", **pt(-600, -100)},
            {"id": "camino_polvora", "nombre": "Camino La Pólvora", "tipo": "calle", **pt(500, -450)},
            {"id": "flanco_norte", "nombre": "Flanco norte de la quebrada", "tipo": "punto", **pt(-150, -560)},
        ],
        "grifos": [
            {"id": "grifo_1", "nombre": "Grifo 1", **pt(-250, -700)},
            {"id": "grifo_2", "nombre": "Grifo 2", **pt(-600, -160)},
            {"id": "grifo_3", "nombre": "Grifo 3", **pt(400, 100)},
        ],
        "zonas_pobladas": [
            {"id": "villa_alto_aromos", "nombre": "Villa Alto Los Aromos", **pt(0, 0),
             "radio_m": 120, "habitantes_aprox": 300, "punto_encuentro": "Cancha Rodelillo"},
        ],
        "unidades": [
            {"id": "151", "nombre": "Unidad 151 (15ª Cía., Rodelillo)", "tipo": "bomba"},
            {"id": "141", "nombre": "Unidad 141 (14ª Cía.)", "tipo": "bomba"},
            {"id": "61", "nombre": "Unidad 61 (forestal)", "tipo": "forestal"},
        ],
    }


@pytest.fixture
def ejemplo() -> list[dict]:
    """Los 7 eventos de data/eventos_ejemplo.json."""
    ruta = Path(__file__).parent.parent / "data" / "eventos_ejemplo.json"
    return json.loads(ruta.read_text(encoding="utf-8"))
