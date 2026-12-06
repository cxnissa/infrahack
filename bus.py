"""Bus compartido: WebSockets conectados + eventos internos entre las dos mitades (contrato §6)."""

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


async def broadcast(msg: dict):
    """Manda `msg` a todos los WebSockets conectados; saca los que se cayeron."""
    caidos = []
    for ws in list(_clientes):
        try:
            await ws.send_json(msg)
        except Exception:
            caidos.append(ws)
    for ws in caidos:
        _clientes.discard(ws)
