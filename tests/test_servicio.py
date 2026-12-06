from datetime import datetime

import pytest

from estado import db, reloj, servicio


@pytest.fixture(autouse=True)
def base_temporal(tmp_path, monkeypatch, lugares):
    """Cada prueba con su propia base, sus lugares de prueba y el reloj en T0."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "prueba.db")
    monkeypatch.setattr(servicio, "_lugares_cache", lugares)
    monkeypatch.setattr(servicio, "_alertas_vistas", set())
    reloj.reiniciar()
    yield
    db.cerrar()
    reloj.reiniciar()


def llegada(emisor="151", **extra):
    return {"fuente": "radio", "emisor": emisor, "tipo": "llegada", "lugar_id": "aromos_p5", **extra}


def test_registrar_asigna_ids_correlativos():
    assert servicio.registrar_evento(llegada())["id"] == "ev_0001"
    assert servicio.registrar_evento(llegada("141"))["id"] == "ev_0002"


def test_registrar_pone_t_con_la_hora_simulada_si_falta():
    ev = servicio.registrar_evento(llegada())
    assert ev["t"].startswith("2026-12-06T15:40")


def test_registrar_respeta_t_y_no_modifica_el_original():
    original = llegada(t="2026-12-06T15:41:00", id="ev_9999")
    ev = servicio.registrar_evento(original)
    assert ev["t"] == "2026-12-06T15:41:00" and ev["id"] == "ev_0001"  # ignora el id que venga
    assert original["id"] == "ev_9999"


def test_estado_actual_refleja_los_eventos():
    servicio.registrar_evento(llegada(t="2026-12-06T15:41:00"))
    est = servicio.estado_actual()
    assert [u["id"] for u in est["unidades"]] == ["151"]
    assert est["eventos"][0]["id"] == "ev_0001"


def test_saltar_adelanta_el_reloj_6_minutos():
    antes = datetime.fromisoformat(servicio.estado_actual()["reloj"])
    reloj.saltar(6)
    despues = datetime.fromisoformat(servicio.estado_actual()["reloj"])
    assert 358 <= (despues - antes).total_seconds() <= 362


def test_con_el_salto_la_unidad_acumula_minutos_sin_reporte():
    servicio.registrar_evento(llegada())
    reloj.saltar(6)
    assert servicio.estado_actual()["unidades"][0]["min_sin_reporte"] >= 6.0


def test_reset_deja_el_estado_vacio_y_reinicia_ids_y_reloj():
    servicio.registrar_evento(llegada())
    reloj.saltar(10)
    servicio.reset()
    est = servicio.estado_actual()
    assert est["unidades"] == [] and est["eventos"] == []
    assert est["reloj"].startswith("2026-12-06T15:40")
    assert servicio.registrar_evento(llegada())["id"] == "ev_0001"


def test_los_eventos_sobreviven_a_cerrar_y_reabrir_la_base():
    servicio.registrar_evento(llegada())
    db.cerrar()
    assert [e["id"] for e in db.listar()] == ["ev_0001"]


def test_corregir_evento_cambia_el_estado_y_marca_corregido():
    ev = servicio.registrar_evento({"fuente": "radio", "emisor": None, "tipo": "llegada", "lugar_id": None, "confianza": 0.4})
    assert servicio.estado_actual()["unidades"] == []
    corregido = servicio.corregir_evento(ev["id"], {"emisor": "141", "lugar_id": "acacias_p3", "id": "otro"})
    assert corregido["id"] == ev["id"] and corregido["corregido"] is True and corregido["confianza"] == 0.4
    u = servicio.estado_actual()["unidades"][0]
    assert u["id"] == "141" and u["lugar_id"] == "acacias_p3"


def test_corregir_evento_inexistente():
    with pytest.raises(KeyError):
        servicio.corregir_evento("ev_0042", {"emisor": "151"})


def fuego_hacia_la_villa():
    servicio.registrar_evento({**llegada(), "tipo": "avance_fuego",
                               "fuego": {"lugar_id": "pasaje_5", "hacia": "villa_alto_aromos"}})


def test_decidir_sugerencia_registra_el_evento_decision():
    fuego_hacia_la_villa()
    sug = servicio.decidir_sugerencia("evac_villa_alto_aromos", "aprobar")
    assert sug["id"] == "evac_villa_alto_aromos" and sug["estado"] == "aprobada"
    ev = db.listar()[-1]
    assert ev["tipo"] == "decision" and ev["fuente"] == "operadora"
    d = ev["decision"]
    assert d["sugerencia_id"] == "evac_villa_alto_aromos" and d["accion"] == "aprobar"
    assert d["distancia_m"] is not None  # sirve para que una evacuación descartada pueda reaparecer


def test_decidir_sugerencia_inexistente_o_ya_decidida_no_guarda_nada():
    with pytest.raises(KeyError):
        servicio.decidir_sugerencia("evac_no_existe", "aprobar")
    fuego_hacia_la_villa()
    servicio.decidir_sugerencia("evac_villa_alto_aromos", "aprobar")
    n = len(db.listar())
    with pytest.raises(ValueError):
        servicio.decidir_sugerencia("evac_villa_alto_aromos", "aprobar")  # doble clic
    assert len(db.listar()) == n


def test_registrar_evento_mal_formado_no_rompe_el_estado():
    ev = servicio.registrar_evento(llegada(pedido="agua", fuego=[1], personas=3, confianza="alta", emisor=151))
    assert ev["pedido"] is None and ev["fuego"] is None and ev["personas"] is None
    assert ev["confianza"] is None and ev["emisor"] == "151"
    assert servicio.estado_actual()["unidades"][0]["id"] == "151"
    assert servicio.registrar_evento(llegada(confianza=7))["confianza"] == 1.0


def test_corregir_evento_tambien_se_normaliza():
    ev = servicio.registrar_evento(llegada())
    out = servicio.corregir_evento(ev["id"], {"pedido": "agua"})
    assert out["pedido"] is None and out["corregido"] is True
    servicio.estado_actual()


def test_decidir_sugerencia_con_accion_invalida():
    with pytest.raises(ValueError):
        servicio.decidir_sugerencia("evac_villa_alto_aromos", "quizas")
    assert db.listar() == []


def test_alertas_nuevas_solo_devuelve_las_que_no_se_habian_visto(monkeypatch):
    alertas = [{"id": "a1"}, {"id": "a2"}]
    monkeypatch.setattr(servicio, "estado_actual", lambda: {"alertas": alertas})
    assert [a["id"] for a in servicio.alertas_nuevas()] == ["a1", "a2"]
    assert servicio.alertas_nuevas() == []
    alertas.append({"id": "a3"})
    assert [a["id"] for a in servicio.alertas_nuevas()] == ["a3"]


def test_reset_olvida_las_alertas_vistas(monkeypatch):
    monkeypatch.setattr(servicio, "_alertas_vistas", {"a1"})
    servicio.reset()
    assert servicio._alertas_vistas == set()


def test_lugares_carga_data_lugares_json_una_sola_vez(monkeypatch):
    monkeypatch.setattr(servicio, "_lugares_cache", None)
    l1 = servicio.lugares()
    assert "centro" in l1 and any(l["id"] == "aromos_p5" for l in l1["lugares"])
    assert servicio.lugares() is l1
