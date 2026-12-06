"""Hora simulada de la demo. Parte en T0 y avanza a velocidad real; se puede adelantar."""
import time
from datetime import datetime, timedelta

T0 = datetime(2026, 12, 6, 15, 40, 0)

_inicio_real = time.monotonic()
_saltos = timedelta(0)
generacion = 0  # sube con cada reinicio: las tareas en segundo plano la comparan para no escribir en una emergencia nueva


def ahora() -> datetime:
    return T0 + timedelta(seconds=time.monotonic() - _inicio_real) + _saltos


def saltar(minutos: float) -> None:
    """Adelanta el reloj (tecla S en el mapa)."""
    global _saltos
    _saltos += timedelta(minutes=minutos)


def reiniciar() -> None:
    """Vuelve a T0."""
    global _inicio_real, _saltos, generacion
    _inicio_real = time.monotonic()
    _saltos = timedelta(0)
    generacion += 1


def fijar(dt: datetime) -> None:
    """Solo para tests: deja el reloj marcando `dt` (y sigue avanzando desde ahí)."""
    global _inicio_real, _saltos
    _inicio_real = time.monotonic()
    _saltos = dt - T0
