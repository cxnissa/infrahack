from datetime import datetime

from estado import reglas
from estado.motor import construir_estado


def hora(hh_mm: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-06T{hh_mm}:00")


def estado(ejemplo, lugares, n, ahora="15:55"):
    # el ejemplo no trae ids: se los ponemos como lo haría la base (ev_0001, ev_0002…)
    evs = [{**e, "id": f"ev_{i:04d}"} for i, e in enumerate(ejemplo[:n], 1)]
    return construir_estado(evs, hora(ahora), lugares)


def unidad(est, id_):
    return next(u for u in est["unidades"] if u["id"] == id_)


def alertas(est, tipo):
    return [a for a in est["alertas"] if a["tipo"] == tipo]


# --- Tests de la spec 04 (1 a 3) ---

def test_1_a_los_5_min_la_151_esta_amarilla_y_sin_alerta_de_silencio(ejemplo, lugares):
    est = estado(ejemplo, lugares, 3, "15:46")
    assert unidad(est, "151")["alerta"] == "amarilla"
    assert alertas(est, "silencio") == []


def test_2_a_los_9_min_la_151_roja_con_su_alerta(ejemplo, lugares):
    est = estado(ejemplo, lugares, 3, "15:50")
    assert unidad(est, "151")["alerta"] == "roja"
    assert alertas(est, "silencio") == [{
        "id": "silencio_151_2026-12-06T15:41:00", "tipo": "silencio", "nivel": "roja",
        "texto": "151 sin reportar hace 9 min", "ref": "151",
    }]
    assert unidad(est, "141")["alerta"] == "amarilla"  # 7 min
    assert unidad(est, "61")["alerta"] is None  # en ruta: no cuenta como silencio


def test_3_el_pedido_de_agua_sin_respuesta_a_los_6_min(ejemplo, lugares):
    est = estado(ejemplo, lugares, 3, "15:47")
    assert alertas(est, "pedido_sin_respuesta") == [{
        "id": "pedido_ped_1", "tipo": "pedido_sin_respuesta", "nivel": "roja",
        "texto": "Pedido de agua de 151 sin respuesta hace 6 min", "ref": "ped_1",
    }]
    assert est["pedidos"][0]["alerta"] == "roja"


# --- Casos de borde de las reglas 1 y 2 ---

def test_antes_de_5_min_no_hay_nada(ejemplo, lugares):
    est = estado(ejemplo, lugares, 1, "15:45")  # 4 min
    assert unidad(est, "151")["alerta"] is None and est["alertas"] == []
    assert est["pedidos"][0]["alerta"] is None


def test_los_umbrales_son_inclusivos(ejemplo, lugares):
    # 151 habló a las 15:41:00 → 15:49 son exactamente 8 min
    assert unidad(estado(ejemplo, lugares, 1, "15:49"), "151")["alerta"] == "roja"
    assert unidad(estado(ejemplo, lugares, 1, "15:48"), "151")["alerta"] == "amarilla"


def test_pedido_atendido_ya_no_alerta(ejemplo, lugares):
    est = estado(ejemplo, lugares, 7, "15:56")
    agua = next(p for p in est["pedidos"] if p["recurso"] == "agua")
    assert agua["alerta"] is None
    assert all(a["ref"] != agua["id"] for a in est["alertas"])


def test_retirada_no_cuenta_como_silencio(lugares):
    evs = [
        {"t": "2026-12-06T15:41:00", "emisor": "61", "tipo": "llegada", "lugar_id": "flanco_norte"},
        {"t": "2026-12-06T15:42:00", "emisor": "61", "tipo": "retirada"},
    ]
    est = construir_estado(evs, hora("16:10"), lugares)
    assert unidad(est, "61")["alerta"] is None and est["alertas"] == []


def test_si_la_unidad_habla_de_nuevo_la_alerta_se_apaga_y_el_id_cambia(lugares):
    ev1 = {"t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "llegada", "lugar_id": "aromos_p5"}
    ev2 = {"t": "2026-12-06T15:52:00", "emisor": "151", "tipo": "ubicacion"}
    rojo1 = construir_estado([ev1], hora("15:50"), lugares)
    assert unidad(rojo1, "151")["alerta"] == "roja"
    habla = construir_estado([ev1, ev2], hora("15:53"), lugares)
    assert unidad(habla, "151")["alerta"] is None and habla["alertas"] == []
    rojo2 = construir_estado([ev1, ev2], hora("16:01"), lugares)
    assert alertas(rojo2, "silencio")[0]["id"] != alertas(rojo1, "silencio")[0]["id"]


def test_8_la_misma_situacion_da_los_mismos_ids(ejemplo, lugares):
    a = estado(ejemplo, lugares, 3, "15:50")
    b = estado(ejemplo, lugares, 3, "15:50")
    assert [x["id"] for x in a["alertas"]] == [x["id"] for x in b["alertas"]]
    assert a["alertas"]


def test_aplicar_modifica_y_devuelve_el_mismo_estado():
    est = {"unidades": [], "pedidos": [], "focos": [], "personas": [], "eventos": [],
           "alertas": [{"id": "vieja"}], "sugerencias": [{"id": "vieja"}]}
    assert reglas.aplicar(est, {}, hora("15:50"), {}) is est
    assert est["alertas"] == [] and est["sugerencias"] == []  # recalcula desde cero


# --- Regla 3: mensaje no entendido (test 4 de la spec) ---

def test_4_el_evento_4_no_se_entendio_y_el_5_lo_deja_atras(ejemplo, lugares):
    est = estado(ejemplo, lugares, 4)
    assert alertas(est, "baja_confianza") == [{
        "id": "conf_ev_0004", "tipo": "baja_confianza", "nivel": "amarilla",
        "texto": "No se entendió a 151 · revisar", "ref": "ev_0004",
    }]
    assert alertas(estado(ejemplo, lugares, 5), "baja_confianza") == []  # la 151 habló claro


def test_la_correccion_apaga_la_alerta_de_confianza(ejemplo, lugares):
    evs = [{**e, "id": f"ev_{i:04d}"} for i, e in enumerate(ejemplo[:4], 1)]
    evs[3]["corregido"] = True
    assert alertas(construir_estado(evs, hora("15:55"), lugares), "baja_confianza") == []


def test_confianza_en_el_limite_no_alerta(lugares):
    def ev(conf):
        return {"id": "ev_0001", "t": "2026-12-06T15:41:00", "fuente": "radio", "emisor": "151", "tipo": "otro", "confianza": conf}

    assert alertas(construir_estado([ev(0.6)], hora("15:42"), lugares), "baja_confianza") == []
    assert len(alertas(construir_estado([ev(0.59)], hora("15:42"), lugares), "baja_confianza")) == 1


def test_emisor_desconocido_dice_una_unidad_y_cada_unidad_cuenta_aparte(lugares):
    evs = [
        {"id": "ev_0001", "t": "2026-12-06T15:41:00", "fuente": "radio", "emisor": None, "tipo": "otro", "confianza": 0.2},
        {"id": "ev_0002", "t": "2026-12-06T15:42:00", "fuente": "radio", "emisor": "141", "tipo": "otro", "confianza": 0.3},
        {"id": "ev_0003", "t": "2026-12-06T15:43:00", "fuente": "radio", "emisor": "61", "tipo": "otro", "confianza": 0.9},
    ]
    textos = sorted(a["texto"] for a in alertas(construir_estado(evs, hora("15:44"), lugares), "baja_confianza"))
    assert textos == ["No se entendió a 141 · revisar", "No se entendió a una unidad · revisar"]


def test_los_mensajes_del_agente_no_generan_alerta_de_confianza(lugares):
    ev = {"id": "ev_0001", "t": "2026-12-06T15:41:00", "fuente": "agente", "emisor": "Central", "tipo": "mensaje_agente", "confianza": 0.1}
    assert alertas(construir_estado([ev], hora("15:42"), lugares), "baja_confianza") == []


# --- Regla 4: sugerencia de evacuación (tests 5 y 6 de la spec) ---

def test_5_sin_fuego_hacia_la_villa_no_se_sugiere_nada(ejemplo, lugares):
    est = estado(ejemplo, lugares, 3)
    assert est["sugerencias"] == [] and alertas(est, "evacuacion") == []


def test_5_con_el_evento_5_se_sugiere_evacuar_la_villa(ejemplo, lugares):
    est = estado(ejemplo, lugares, 5)
    (sug,) = est["sugerencias"]
    assert sug["id"] == "evac_villa_alto_aromos" and sug["tipo"] == "evacuacion"
    assert sug["estado"] == "pendiente" and sug["zona_id"] == "villa_alto_aromos"
    assert sug["distancia_m"] == 230  # ~350 m al centro − 120 m de radio, a 10 m
    assert sug["habitantes_aprox"] == 300 and sug["zona_nombre"] == "Villa Alto Los Aromos"
    assert sug["texto_borrador"] == (
        "SOLICITUD SIMULADA a Senapred · Alerta de evacuación para Villa Alto Los Aromos. Incendio forestal a 230 m. Punto de encuentro: Cancha Rodelillo."
    )
    (alerta,) = alertas(est, "evacuacion")
    assert alerta["id"] == "evac_villa_alto_aromos" and alerta["nivel"] == "roja" and alerta["ref"] == sug["id"]
    assert alerta["texto"] == "Fuego a 230 m de Villa Alto Los Aromos: ¿pedir evacuación a Senapred? · con personas reportadas"


def test_6_aprobada_deja_la_sugerencia_y_quita_la_alerta(ejemplo, lugares):
    est = estado(ejemplo, lugares, 6)
    assert [s["estado"] for s in est["sugerencias"]] == ["aprobada"]
    assert alertas(est, "evacuacion") == []


def test_descartada(ejemplo, lugares):
    evs = [{**e, "id": f"ev_{i:04d}"} for i, e in enumerate(ejemplo[:6], 1)]
    evs[5] = {**evs[5], "decision": {"sugerencia_id": "evac_villa_alto_aromos", "accion": "descartar"}}
    est = construir_estado(evs, hora("15:55"), lugares)
    assert [s["estado"] for s in est["sugerencias"]] == ["descartada"]
    assert alertas(est, "evacuacion") == []


def test_se_sugiere_por_cercania_aunque_el_fuego_no_vaya_hacia_la_villa(lugares):
    # pasaje_5 está a ~230 m del borde de la villa: con hacia=None solo dispara si el umbral lo permite
    ev = {"id": "ev_0001", "t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "avance_fuego",
          "fuego": {"lugar_id": "pasaje_5", "hacia": None, "intensidad": "alto"}}
    assert construir_estado([ev], hora("15:42"), lugares)["sugerencias"] == []  # 230 m > 200 m
    cerca = {**ev, "fuego": {"lugar_id": "villa_alto_aromos", "hacia": None, "intensidad": "alto"}}
    (sug,) = construir_estado([cerca], hora("15:42"), lugares)["sugerencias"]
    assert sug["distancia_m"] == 0  # el fuego está dentro de la zona: nunca negativa


def test_sin_personas_el_texto_no_las_menciona(lugares):
    ev = {"id": "ev_0001", "t": "2026-12-06T15:41:00", "emisor": "151", "tipo": "avance_fuego",
          "fuego": {"lugar_id": "pasaje_5", "hacia": "villa_alto_aromos", "intensidad": "alto"}}
    (alerta,) = alertas(construir_estado([ev], hora("15:42"), lugares), "evacuacion")
    assert alerta["texto"] == "Fuego a 230 m de Villa Alto Los Aromos: ¿pedir evacuación a Senapred?"


def test_8_las_sugerencias_tambien_son_deterministas(ejemplo, lugares):
    a, b = estado(ejemplo, lugares, 5), estado(ejemplo, lugares, 5)
    assert a["sugerencias"] == b["sugerencias"] and a["alertas"] == b["alertas"]


def _descartada_a(distancia_m, ejemplo, lugares, fuego_en):
    """Fuego yendo hacia la villa, descartado a `distancia_m`; luego el fuego pasa a `fuego_en`."""
    base = [{**ejemplo[4], "id": "ev_0001"}]
    dec = {"id": "ev_0002", "t": "2026-12-06T15:52:00", "fuente": "operadora", "emisor": "Central",
           "tipo": "decision", "decision": {"sugerencia_id": "evac_villa_alto_aromos", "accion": "descartar",
                                            "distancia_m": distancia_m}}
    mov = {"id": "ev_0003", "t": "2026-12-06T15:54:00", "fuente": "radio", "emisor": "151", "tipo": "avance_fuego",
           "fuego": {"lugar_id": fuego_en, "hacia": "villa_alto_aromos"}, "confianza": 0.9}
    return construir_estado(base + [dec, mov], hora("15:55"), lugares)


def test_descartada_reaparece_si_el_fuego_se_acerca_mucho(ejemplo, lugares):
    est = _descartada_a(900, ejemplo, lugares, "pasaje_5")  # descartó a 900 m; ahora está a ~230 m
    assert [s["estado"] for s in est["sugerencias"]] == ["pendiente"]
    assert alertas(est, "evacuacion")


def test_descartada_sigue_descartada_si_el_fuego_no_se_acerco(ejemplo, lugares):
    est = _descartada_a(250, ejemplo, lugares, "pasaje_5")  # ~230 m: casi igual que cuando se descartó
    assert [s["estado"] for s in est["sugerencias"]] == ["descartada"]


def test_no_entendido_se_detecta_aunque_el_evento_salga_de_la_ventana_de_30(lugares):
    from estado.motor import MAX_EVENTOS
    dudoso = {"id": "ev_0000", "t": "2026-12-06T15:41:00", "fuente": "radio", "emisor": "151",
              "tipo": "otro", "confianza": 0.2, "corregido": False}
    ruido = [{"id": f"ev_{i:04d}", "t": "2026-12-06T15:42:00", "fuente": "agente", "emisor": "Central",
              "tipo": "mensaje_agente", "confianza": 1.0} for i in range(1, MAX_EVENTOS + 5)]
    est = construir_estado([dudoso] + ruido, hora("15:45"), lugares)
    assert [a["ref"] for a in alertas(est, "baja_confianza")] == ["ev_0000"]
