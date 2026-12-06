"""Caja negra (spec 07): el parte sale de los eventos y el estado."""
import pytest

from estado.motor import construir_estado
from estado.parte import generar_parte

from datetime import datetime


@pytest.fixture
def parte(ejemplo, lugares):
    estado = construir_estado(ejemplo, datetime(2026, 12, 6, 15, 58), lugares)
    return generar_parte(ejemplo, estado, lugares)


def test_decision_aprobada_y_pedido_atendido(parte):
    assert "aprobada por la operadora 15:52" in parte
    assert "1 atendido" in parte
    assert "sugerida 15:51" in parte
    assert "agua 12 min" in parte


def test_resumen_calculado(parte):
    assert "- Unidades: 141, 151, 61" in parte
    assert "- Pedidos: 2 (1 atendido, 1 pendiente: Carabineros)" in parte
    assert "Mensajes no entendidos: 1 (c04) · corregidos por la operadora: 0" in parte
    assert "hora simulada 15:41–15:53" in parte


def test_linea_de_tiempo_ordenada_y_completa(parte, ejemplo):
    filas = [l for l in parte.splitlines() if l.startswith("| ") and l[2].isdigit()]
    assert len(filas) == len(ejemplo)
    horas = [f.split("|")[1].strip() for f in filas]
    assert horas == sorted(horas)
    assert "| 15:52 | operadora | Central | Aprueba evacuación Villa Alto Los Aromos | — |" in parte
    assert "| 15:41 | radio | 151 → Central |" in parte and "| 90% |" in parte


def test_mensaje_del_agente_y_correccion(ejemplo, lugares):
    evs = ejemplo + [{"t": "2026-12-06T15:54:00", "fuente": "agente", "emisor": "Central", "receptor": "151",
                      "tipo": "mensaje_agente", "texto_original": "Central a 151 | conforme", "confianza": 1.0}]
    evs[3] = {**evs[3], "corregido": True}
    estado = construir_estado(evs, datetime(2026, 12, 6, 15, 58), lugares)
    p = generar_parte(evs, estado, lugares)
    assert "| 15:54 | agente | Central → 151 | Central a 151 / conforme | — |" in p
    assert "(corregido por la operadora)" in p
    assert "corregidos por la operadora: 1" in p


def test_sin_eventos(lugares):
    p = generar_parte([], construir_estado([], datetime(2026, 12, 6, 15, 40), lugares), lugares)
    assert "Sin eventos registrados" in p and "no se sugirió" in p
