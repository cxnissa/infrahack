import copy
from datetime import datetime

from estado.motor import construir_estado

AHORA = datetime(2026, 12, 6, 15, 50, 0)


def estado(ejemplo, lugares, n, ahora=AHORA):
    """Estado después de los primeros n eventos del ejemplo."""
    return construir_estado(ejemplo[:n], ahora, lugares)


def unidad(est, id_):
    return next((u for u in est["unidades"] if u["id"] == id_), None)


def test_sin_eventos_no_hay_nada(lugares):
    est = construir_estado([], AHORA, lugares)
    assert est["unidades"] == [] and est["focos"] == [] and est["pedidos"] == []
    assert est["personas"] == [] and est["eventos"] == []
    assert est["reloj"] == "2026-12-06T15:50:00"


def test_evento_1_llegada_fuego_y_pedido(ejemplo, lugares):
    est = estado(ejemplo, lugares, 1)
    u = unidad(est, "151")
    assert u["estado"] == "en_lugar" and u["lugar_id"] == "aromos_p5"
    assert u["lat"] is not None and u["lon"] is not None
    assert len(est["focos"]) == 1
    foco = est["focos"][0]
    assert foco["id"] == "foco_1" and foco["lugar_id"] == "quebrada_peumo" and foco["hacia"] == "pasaje_5"
    assert foco["hacia_lat"] is not None and foco["intensidad"] == "medio"
    assert len(est["pedidos"]) == 1
    p = est["pedidos"][0]
    assert p["recurso"] == "agua" and p["estado"] == "pendiente" and p["emisor"] == "151"
    assert p["lugar_id"] == "aromos_p5"


def test_solo_aparecen_las_unidades_que_hablaron(ejemplo, lugares):
    est = estado(ejemplo, lugares, 1)
    assert [u["id"] for u in est["unidades"]] == ["151"]


def test_evento_2_la_61_va_en_ruta(ejemplo, lugares):
    est = estado(ejemplo, lugares, 2)
    assert unidad(est, "61")["estado"] == "en_ruta"
    assert unidad(est, "61")["lugar_id"] == "camino_polvora"


def test_minutos_sin_reporte(ejemplo, lugares):
    est = estado(ejemplo, lugares, 3, ahora=AHORA)
    assert unidad(est, "151")["min_sin_reporte"] == 9.0
    assert unidad(est, "141")["min_sin_reporte"] == 7.0
    assert est["pedidos"][0]["min_esperando"] == 9.0


def test_evento_3_pregunta_deja_a_la_141_en_el_lugar(ejemplo, lugares):
    u = unidad(estado(ejemplo, lugares, 3), "141")
    assert u["estado"] == "en_lugar" and u["lugar_id"] == "acacias_p3"


def test_evento_4_actualiza_reporte_pero_no_posicion(ejemplo, lugares):
    antes = unidad(estado(ejemplo, lugares, 3), "151")
    despues = unidad(estado(ejemplo, lugares, 4), "151")
    assert despues["ultimo_reporte"] == "2026-12-06T15:50:30"
    assert despues["lugar_id"] == antes["lugar_id"] == "aromos_p5"
    assert (despues["lat"], despues["lon"]) == (antes["lat"], antes["lon"])


def test_evento_5_el_fuego_avanza_hay_personas_y_la_151_se_repliega(ejemplo, lugares):
    est = estado(ejemplo, lugares, 5)
    foco = est["focos"][0]
    assert len(est["focos"]) == 1  # sigue siendo un solo foco
    assert foco["lugar_id"] == "pasaje_5" and foco["hacia"] == "villa_alto_aromos"
    assert foco["intensidad"] == "alto"
    assert len(est["personas"]) == 1
    assert est["personas"][0]["lugar_id"] == "villa_alto_aromos" and est["personas"][0]["lat"] is not None
    assert unidad(est, "151")["lugar_id"] == "aromos_acacias"
    # ahora hay dos pedidos pendientes: agua y carabineros
    assert [(p["recurso"], p["estado"]) for p in est["pedidos"]] == [("agua", "pendiente"), ("carabineros", "pendiente")]
    assert est["pedidos"][1]["id"] == "ped_2"


def test_evento_6_decision_no_cambia_el_mapa(ejemplo, lugares):
    a, b = estado(ejemplo, lugares, 5), estado(ejemplo, lugares, 6)
    assert a["unidades"] == b["unidades"] and a["pedidos"] == b["pedidos"] and a["focos"] == b["focos"]
    assert b["eventos"][0]["tipo"] == "decision"


def test_evento_7_cierra_el_pedido_de_agua(ejemplo, lugares):
    est = estado(ejemplo, lugares, 7)
    agua = next(p for p in est["pedidos"] if p["recurso"] == "agua")
    carab = next(p for p in est["pedidos"] if p["recurso"] == "carabineros")
    assert agua["estado"] == "atendido" and agua["min_esperando"] is None
    assert carab["estado"] == "pendiente"  # es lo que responde el MCP en la demo
    u = unidad(est, "61")
    assert u["estado"] == "en_lugar" and u["lugar_id"] == "flanco_norte"


def test_atendido_cierra_el_mas_antiguo_del_mismo_recurso(lugares):
    def ev(estado_, t):
        return {"t": t, "emisor": "151", "tipo": "pedido", "pedido": {"recurso": "agua", "estado": estado_}}

    evs = [ev("pendiente", "2026-12-06T15:41:00"), ev("pendiente", "2026-12-06T15:42:00"), ev("atendido", "2026-12-06T15:43:00")]
    est = construir_estado(evs, AHORA, lugares)
    assert [p["estado"] for p in est["pedidos"]] == ["atendido", "pendiente"]


def test_atendido_sin_pendiente_se_ignora(lugares):
    evs = [{"t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "confirmacion",
            "pedido": {"recurso": "agua", "estado": "atendido"}}]
    assert construir_estado(evs, AHORA, lugares)["pedidos"] == []


def test_emisor_nulo_o_desconocido_no_rompe(lugares):
    evs = [
        {"t": "2026-12-06T15:41:00", "emisor": None, "tipo": "otro", "lugar_id": "aromos_p5"},
        {"t": "2026-12-06T15:42:00", "emisor": "Central", "tipo": "mensaje_agente", "fuente": "agente"},
        {"t": "2026-12-06T15:43:00", "emisor": "999", "tipo": "llegada", "lugar_id": "aromos_p5"},
    ]
    est = construir_estado(evs, AHORA, lugares)
    assert est["unidades"] == []
    assert len(est["eventos"]) == 3


def test_lugar_sin_coordenadas_se_ignora(lugares, capsys):
    evs = [{"t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "llegada", "lugar_id": "inventado"}]
    u = unidad(construir_estado(evs, AHORA, lugares), "151")
    assert u["estado"] == "en_lugar" and u["lugar_id"] is None and u["lat"] is None
    assert "inventado" in capsys.readouterr().out


def test_retirada(lugares):
    evs = [
        {"t": "2026-12-06T15:41:00", "emisor": "61", "tipo": "llegada", "lugar_id": "flanco_norte"},
        {"t": "2026-12-06T15:45:00", "emisor": "61", "tipo": "retirada"},
    ]
    assert unidad(construir_estado(evs, AHORA, lugares), "61")["estado"] == "retirada"


def test_fuego_incompleto_conserva_lo_anterior(lugares):
    evs = [
        {"t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "avance_fuego",
         "fuego": {"lugar_id": "pasaje_5", "hacia": "villa_alto_aromos", "intensidad": "alto"}},
        {"t": "2026-12-06T15:42:00", "emisor": "151", "tipo": "avance_fuego",
         "fuego": {"lugar_id": None, "hacia": None, "intensidad": None}},
    ]
    foco = construir_estado(evs, AHORA, lugares)["focos"][0]
    assert foco["lugar_id"] == "pasaje_5" and foco["hacia"] == "villa_alto_aromos" and foco["intensidad"] == "alto"
    assert foco["t"] == "2026-12-06T15:42:00"


def test_foco_que_se_mueve_olvida_la_direccion_vieja(lugares):
    evs = [
        {"t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "avance_fuego",
         "fuego": {"lugar_id": "quebrada_peumo", "hacia": "pasaje_5", "intensidad": "medio"}},
        {"t": "2026-12-06T15:42:00", "emisor": "151", "tipo": "avance_fuego",
         "fuego": {"lugar_id": "pasaje_5", "hacia": None, "intensidad": "alto"}},
    ]
    foco = construir_estado(evs, AHORA, lugares)["focos"][0]
    assert foco["lugar_id"] == "pasaje_5" and foco["hacia"] is None and foco["hacia_lat"] is None


def test_personas_no_se_repiten_por_lugar(lugares):
    pe = {"lugar_id": "villa_alto_aromos", "detalle": "vecinos"}
    evs = [{"t": f"2026-12-06T15:4{i}:00", "emisor": "151", "tipo": "alerta_personas", "personas": pe} for i in range(3)]
    assert len(construir_estado(evs, AHORA, lugares)["personas"]) == 1


def test_eventos_ultimos_30_el_mas_nuevo_primero(lugares):
    evs = [{"id": f"ev_{i:04d}", "t": "2026-12-06T15:41:00", "emisor": None, "tipo": "otro"} for i in range(1, 41)]
    est = construir_estado(evs, AHORA, lugares)
    assert len(est["eventos"]) == 30
    assert est["eventos"][0]["id"] == "ev_0040" and est["eventos"][-1]["id"] == "ev_0011"


def test_es_pura_no_modifica_sus_argumentos(ejemplo, lugares):
    ej0, lu0 = copy.deepcopy(ejemplo), copy.deepcopy(lugares)
    a = construir_estado(ejemplo, AHORA, lugares)
    b = construir_estado(ejemplo, AHORA, lugares)
    assert ejemplo == ej0 and lugares == lu0
    assert a == b


def test_el_reloj_corre_sin_nuevos_eventos(ejemplo, lugares):
    antes = unidad(estado(ejemplo, lugares, 3), "151")["min_sin_reporte"]
    despues = unidad(estado(ejemplo, lugares, 3, ahora=datetime(2026, 12, 6, 15, 56, 0)), "151")["min_sin_reporte"]
    assert despues - antes == 6.0
