import asyncio
import json

import pytest

from voz import agente, config, tts


@pytest.fixture(autouse=True)
def sin_tts(monkeypatch):
    async def falso(texto):
        return None
    monkeypatch.setattr(tts, "hablar", falso)


def ejemplo(clip):
    evs = json.loads((config.DATA / "eventos_ejemplo.json").read_text())
    return next(e for e in evs if e["clip_id"] == clip)


ESTADO = {"unidades": [{"id": "151", "lugar_id": "aromos_p5", "lat": -33.0600, "lon": -71.5800,
                        "ultimo_reporte": "x", "min_sin_reporte": 8.8}],
          "pedidos": [{"emisor": "151", "recurso": "carabineros", "estado": "pendiente"}]}


def run(c):
    return asyncio.run(c)


def test_acuse_pedido_c01():
    m = run(agente.reaccionar_evento(ejemplo("c01"), ESTADO))
    assert len(m) == 1 and m[0]["motivo"] == "respuesta"
    assert "pedido de agua recibido" in m[0]["texto"] and m[0]["para"] == "151"


def test_repita_c04():
    m = run(agente.reaccionar_evento(ejemplo("c04"), ESTADO))
    assert m[0]["motivo"] == "repita" and "Repita lentamente su ubicación" in m[0]["texto"]


def test_repita_sin_emisor():
    ev = {**ejemplo("c04"), "emisor": None}
    assert "unidad que llama" in run(agente.reaccionar_evento(ev, ESTADO))[0]["texto"]


def test_grifo_c03():
    ev = ejemplo("c03")
    ev["texto_original"] = "Ciento cuarenta y uno a Central, ¿grifo más cercano?"
    m = run(agente.reaccionar_evento(ev, ESTADO))[0]
    assert "Grifo Las Acacias" in m["texto"] or "Grifo" in m["texto"]
    assert "metros al" in m["texto"] and m["para"] == "141"
    d = int(m["texto"].split(", ")[-1].split(" metros")[0].split()[-1])
    assert d % 10 == 0


def test_pedidos_pendientes():
    ev = {**ejemplo("c03"), "texto_original": "¿Qué pedidos están pendientes?", "detalle": ""}
    assert "carabineros de la 151" in run(agente.reaccionar_evento(ev, ESTADO))[0]["texto"]


def test_otra_pregunta():
    ev = {**ejemplo("c03"), "texto_original": "¿Hay viento?", "detalle": ""}
    assert "consulta en curso" in run(agente.reaccionar_evento(ev, ESTADO))[0]["texto"]


def test_no_responde_al_agente_ni_operadora():
    for f in ("agente", "operadora"):
        assert run(agente.reaccionar_evento({**ejemplo("c04"), "fuente": f}, ESTADO)) == []


def test_sin_respuesta_a_eventos_normales():
    assert run(agente.reaccionar_evento(ejemplo("c02"), ESTADO)) == []


def test_silencio():
    a = {"tipo": "silencio", "nivel": "roja", "texto": "151 sin reportar hace 8 min", "ref": "151"}
    m = run(agente.reaccionar_alerta(a, ESTADO))[0]
    assert m["motivo"] == "silencio" and "Sin reporte hace 9 minutos" in m["texto"]


def test_evacuacion():
    s = {"zona_id": "villa_alto_aromos", "estado": "aprobada"}
    m = run(agente.anunciar_decision(s))[0]
    assert m["motivo"] == "evacuacion" and "Punto de encuentro" in m["texto"]
    assert run(agente.anunciar_decision({**s, "estado": "descartada"})) == []
