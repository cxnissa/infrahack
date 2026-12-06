import asyncio

from voz import llm


def _parchar(monkeypatch, principal):
    llamadas = []

    async def falso(mensajes, perfil="principal", json_out=True, temperature=0):
        llamadas.append(perfil)
        if perfil == "principal":
            return await principal()
        return {"emisor": "151", "tipo": "otro"}

    monkeypatch.setattr(llm, "completar", falso)
    return llamadas


def test_principal_ok_no_usa_secundario(monkeypatch):
    async def ok():
        return {"emisor": "141"}
    llamadas = _parchar(monkeypatch, ok)
    assert asyncio.run(llm.extraer_evento("x"))["emisor"] == "141"
    assert llamadas == ["principal"]


def test_principal_falla_usa_secundario(monkeypatch):
    async def falla():
        raise llm.ErrorLLM("HTTP 500")
    llamadas = _parchar(monkeypatch, falla)
    assert asyncio.run(llm.extraer_evento("x"))["emisor"] == "151"
    assert llamadas == ["principal", "secundario"]


def test_principal_lento_usa_secundario(monkeypatch):
    async def lento():
        await asyncio.sleep(1)
        return {"emisor": "141"}
    llamadas = _parchar(monkeypatch, lento)
    monkeypatch.setattr(llm, "LIMITE_PRINCIPAL_S", 0.05)
    assert asyncio.run(llm.extraer_evento("x"))["emisor"] == "151"
    assert llamadas == ["principal", "secundario"]


def test_sin_respaldo_propaga_el_error(monkeypatch):
    async def falla():
        raise llm.ErrorLLM("HTTP 500")
    _parchar(monkeypatch, falla)
    try:
        asyncio.run(llm.extraer_evento("x", respaldo=False))
        assert False
    except llm.ErrorLLM:
        pass
