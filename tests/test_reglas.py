from datetime import datetime

from estado import reglas
from estado.motor import construir_estado


def hora(hh_mm: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-06T{hh_mm}:00")


def estado(ejemplo, lugares, n, ahora):
    return construir_estado(ejemplo[:n], hora(ahora), lugares)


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
    est = {"unidades": [], "pedidos": [], "alertas": [{"id": "vieja"}], "sugerencias": [{"id": "vieja"}]}
    assert reglas.aplicar(est, {}, hora("15:50"), {}) is est
    assert est["alertas"] == [] and est["sugerencias"] == []  # recalcula desde cero
