"""Bus compartido: WebSockets conectados + eventos internos entre las dos mitades (contrato §6)."""
import asyncio

_clientes: set = set()           # WebSockets conectados
_handlers: dict[str, list] = {}  # nombre → funciones async


def on(nombre: str, fn):
    """Registra una función async que se llama cuando alguien emite `nombre`."""
    _handlers.setdefault(nombre, []).append(fn)


async def emitir(nombre: str, data: dict):
    """Llama a todas las funciones registradas para `nombre`."""
    for fn in _handlers.get(nombre, []):
        try:
            await fn(data)
        except Exception as e:  # un handler roto no debe botar el servidor
            print(f"[bus] error en handler de '{nombre}':", e)


TIMEOUT_ENVIO = 2  # segundos: un navegador dormido no puede frenar el loop de 1 s


async def _enviar(ws, msg: dict) -> bool:
    try:
        await asyncio.wait_for(ws.send_json(msg), TIMEOUT_ENVIO)
        return True
    except Exception:  # caído, lento o con error
        return False


async def broadcast(msg: dict):
    """Manda `msg` a todos los WebSockets conectados a la vez; saca los que fallan o tardan más de 2 s."""
    clientes = list(_clientes)
    resultados = await asyncio.gather(*(_enviar(ws, msg) for ws in clientes))
    for ws, ok in zip(clientes, resultados):
        if not ok:
            _clientes.discard(ws)
