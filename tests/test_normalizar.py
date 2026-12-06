import asyncio
import json
from pathlib import Path

from voz.normalizar import normalizar
from voz.pipeline import procesar_clip

L = json.loads((Path(__file__).parent.parent / "data" / "lugares.json").read_text())


def n(crudo, stt=0.95, texto="x"):
    return normalizar(crudo, texto, stt, L)


def test_emisor_numerico_y_variantes():
    assert n({"emisor": 151})["emisor"] == "151"
    assert n({"emisor": "Ciento cincuenta y uno a Central"})["emisor"] == "151"
    assert n({"emisor": "150 y 1"})["emisor"] == "151"
    assert n({"emisor": "ciento cuarenta y uno"})["emisor"] == "141"
    assert n({"emisor": "la forestal"})["emisor"] == "61"
    assert n({"emisor": None})["emisor"] is None


def test_emisor_desde_texto_si_llm_falla():
    ev = n({"emisor": "desconocido"}, texto="Sesenta y uno a Central. En ruta")
    assert ev["emisor"] == "61"


def test_lugar_fuzzy_distingue_pasajes():
    assert n({"lugar": "Pasaje cinco"})["lugar_id"] == "pasaje_5"
    assert n({"lugar": "las acacias con pasaje tres"})["lugar_id"] == "acacias_p3"
    assert n({"lugar": "los aromos con las acacias"})["lugar_id"] == "aromos_acacias"
    assert n({"lugar_id": "inventado_99", "lugar": "Camino La Pólvora"})["lugar_id"] == "camino_polvora"
    assert n({"lugar_id": "inventado_99", "lugar": "la luna"})["lugar_id"] is None


def test_ids_invalidos_en_fuego_y_personas():
    ev = n({"emisor": "151", "tipo": "avance_fuego", "lugar_id": "aromos_p5",
            "fuego": {"lugar_id": "pasaje_5", "hacia": "la villa", "intensidad": "enorme"},
            "personas": {"lugar_id": "villa_alto_aromos", "detalle": "vecinos"}})
    assert ev["fuego"]["hacia"] == "villa_alto_aromos" and ev["fuego"]["intensidad"] == "medio"
    assert ev["personas"]["lugar_id"] == "villa_alto_aromos"


def test_tipo_invalido_y_pedido():
    ev = n({"emisor": "151", "tipo": "explosion", "pedido": {"recurso": "Carabineros", "estado": "?"}})
    assert ev["tipo"] == "otro"
    assert ev["pedido"] == {"recurso": "carabineros", "estado": "pendiente"}
    assert n({"emisor": "151", "tipo": "decision"})["tipo"] == "otro"


def test_confianza():
    base = n({"emisor": "151", "tipo": "llegada", "lugar_id": "aromos_p5", "confianza_llm": 0.9}, stt=0.95)
    assert base["confianza"] == 0.9                      # min(stt, llm)
    sin_emisor = n({"emisor": None, "tipo": "otro", "confianza_llm": 0.9})
    assert sin_emisor["confianza"] == 0.45               # x0.5
    sin_lugar = n({"emisor": "151", "tipo": "llegada", "lugar_id": None, "confianza_llm": 0.9})
    assert sin_lugar["confianza"] == 0.63                # x0.7
    assert n({"emisor": "151", "tipo": "otro", "confianza_llm": "basura"})["confianza"] <= 0.5


def test_campos_del_contrato():
    ev = n({"emisor": "151"})
    assert ev["fuente"] == "radio" and ev["receptor"] == "Central" and ev["decision"] is None
    assert ev["corregido"] is False and "id" not in ev


def test_archivo_corrupto_no_lanza(tmp_path):
    malo = tmp_path / "malo.wav"
    malo.write_bytes(b"esto no es audio")
    ev = asyncio.run(procesar_clip(str(malo), "malo"))
    assert ev["tipo"] == "otro" and ev["confianza"] == 0.0
    ev = asyncio.run(procesar_clip(str(tmp_path / "no_existe.wav"), "x"))
    assert ev["tipo"] == "otro" and ev["confianza"] == 0.0
