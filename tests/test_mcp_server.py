"""Prueba mcp_server con un estado de ejemplo (sin red ni servidor)."""
import mcp_server as m

ESTADO = {
    "reloj": "2026-12-06T15:50:00",
    "unidades": [
        {"id": "151", "estado": "en_lugar", "lugar_id": "aromos_p5",
         "ultimo_reporte": "2026-12-06T15:41:10", "min_sin_reporte": 8.8, "alerta": "roja"},
        {"id": "141", "estado": "en_ruta", "lugar_id": None,
         "ultimo_reporte": "2026-12-06T15:49:00", "min_sin_reporte": 1.0, "alerta": None},
    ],
    "focos": [{"id": "foco_1", "lugar_id": "quebrada_peumo", "hacia": "pasaje_5", "intensidad": "alto"}],
    "pedidos": [
        {"id": "p1", "emisor": "151", "recurso": "agua", "lugar_id": "aromos_p5",
         "estado": "pendiente", "t": "2026-12-06T15:41:10", "min_esperando": 8.8, "alerta": "roja"},
        {"id": "p2", "emisor": "141", "recurso": "refuerzo", "lugar_id": "aromos_p5",
         "estado": "atendido", "t": "2026-12-06T15:42:00", "min_esperando": 0},
    ],
    "personas": [],
    "alertas": [{"id": "a", "nivel": "roja", "texto": "151 sin reportar hace 8 min"}],
    "sugerencias": [{"id": "evac_x", "zona_id": "villa_alto_aromos", "distancia_m": 140,
                     "estado": "pendiente", "texto_borrador": "ALERTA SIMULADA · Evacúe."}],
}
EVENTOS = [
    {"t": "2026-12-06T15:41:10", "emisor": "151", "receptor": "Central", "texto_original": "En el lugar."},
    {"t": "2026-12-06T15:30:00", "emisor": "Central", "receptor": "151", "detalle": "Salga a Aromos."},
]


def falso(monkeypatch):
    monkeypatch.setattr(m, "_get", lambda r: ESTADO if r == "/api/estado" else EVENTOS)


def test_estado(monkeypatch):
    falso(monkeypatch)
    t = m.estado_emergencia()
    assert "15:50" in t and "151" in t and "Pedidos pendientes: 1" in t
    assert "151 sin reportar hace 8 min" in t and "pendientes de aprobación: 1" in t


def test_pedidos(monkeypatch):
    falso(monkeypatch)
    t = m.pedidos_pendientes()
    assert "agua" in t and "15:41" in t and "refuerzo" not in t


def test_sin_reporte(monkeypatch):
    falso(monkeypatch)
    assert "151" in m.unidades_sin_reporte(5) and "141" not in m.unidades_sin_reporte(5)
    assert "Ninguna" in m.unidades_sin_reporte(30)


def test_linea(monkeypatch):
    falso(monkeypatch)
    todo = m.linea_de_tiempo().splitlines()
    assert todo[0].startswith("15:30") and todo[1] == "15:41 · 151 → Central · En el lugar."
    larga = {"t": "2026-12-06T15:41:10", "emisor": "151", "receptor": "Central", "detalle": "x" * 300}
    assert len(m._fmt_evento(larga)) < 160 and m._fmt_evento(larga).endswith("...")
    corto = {"t": "2026-12-06T15:41:10", "emisor": "151", "detalle": "corto", "texto_original": "largo " * 20}
    assert m._fmt_evento(corto).endswith("corto")
    assert len(m.linea_de_tiempo(15).splitlines()) == 1


def test_sugerencias(monkeypatch):
    falso(monkeypatch)
    t = m.sugerencias_pendientes()
    assert "140 m" in t and "Solo la operadora" in t


def test_servidor_apagado(monkeypatch):
    def boom(r):
        raise m.SinServidor("x")
    monkeypatch.setattr(m, "_get", boom)
    for f in (m.estado_emergencia, m.pedidos_pendientes, m.unidades_sin_reporte,
              m.linea_de_tiempo, m.sugerencias_pendientes):
        assert f() == m.SIN_SERVIDOR


def test_sin_pedidos(monkeypatch):
    monkeypatch.setattr(m, "_get", lambda r: {"pedidos": []})
    assert m.pedidos_pendientes() == "No hay pedidos pendientes."


def test_sugerencias_vacias_explica(monkeypatch):
    monkeypatch.setattr(m, "_get", lambda r: {"sugerencias": []})
    t = m.sugerencias_pendientes()
    assert "No hay sugerencias" in t and "no significa" in t


def test_linea_agente_muestra_lo_dicho():
    ev = {"t": "2026-12-06T15:53:00", "fuente": "agente", "emisor": "Central", "receptor": "141",
          "detalle": "silencio", "texto_original": "Central a 141. Sin reporte hace 9 minutos."}
    assert m._fmt_evento(ev).endswith("Sin reporte hace 9 minutos.")
