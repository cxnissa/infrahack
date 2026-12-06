"""Manda los eventos de data/eventos_ejemplo.json al servidor, uno por uno (sirve para probar el mapa sin la voz).

    python -m estado.cargar_ejemplo [--url http://localhost:8000] [--pausa 2] [--hasta 5]

`--hasta N` manda solo los primeros N eventos. Con `--hasta 5` la evacuación queda pendiente
(el evento 6 es la aprobación de la operadora) para probar la tarjeta Aprobar/Descartar.

Primero reinicia la emergencia. Antes de cada evento adelanta el reloj simulado hasta la hora `t`
del evento, así los minutos sin reporte y los pedidos esperando quedan coherentes.
"""
import argparse
import json
import sys
import time
from datetime import datetime

import httpx

from . import config

EJEMPLO = config.DATA_DIR / "eventos_ejemplo.json"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default=f"http://localhost:{config.PORT}")
    ap.add_argument("--pausa", type=float, default=2.0, help="segundos entre eventos")
    ap.add_argument("--hasta", type=int, default=None, help="solo los primeros N eventos")
    args = ap.parse_args()

    eventos = json.loads(EJEMPLO.read_text(encoding="utf-8"))[: args.hasta]
    try:
        with httpx.Client(base_url=args.url, timeout=10) as c:
            c.post("/api/reset").raise_for_status()
            for i, ev in enumerate(eventos, 1):
                reloj = datetime.fromisoformat(c.get("/api/estado").json()["reloj"])
                falta = (datetime.fromisoformat(ev["t"]) - reloj).total_seconds() / 60
                if falta > 0:
                    c.post("/api/reloj/saltar", json={"minutos": falta}).raise_for_status()
                guardado = c.post("/api/evento", json=ev).json()
                print(f"{i}/{len(eventos)} {guardado['id']} {ev['t'][11:16]} {ev['tipo']:<14} {ev.get('emisor')}")
                if i < len(eventos):
                    time.sleep(args.pausa)
    except httpx.HTTPError as e:
        print(f"No se pudo hablar con el servidor en {args.url}: {e}\n¿Está corriendo `python server.py`?")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
