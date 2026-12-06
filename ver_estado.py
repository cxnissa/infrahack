import json, sys
from datetime import datetime
from estado.motor import construir_estado
L = json.load(open("data/lugares.json", encoding="utf-8"))
E = json.load(open("data/eventos_ejemplo.json", encoding="utf-8"))
n = int(sys.argv[1]) if len(sys.argv) > 1 else 7
est = construir_estado(E[:n], datetime(2026, 12, 6, 15, 50), L)
for k in ("unidades", "focos", "pedidos", "personas"):
    print("==", k)
    for x in est[k]:
        print("  ", {c: x[c] for c in x if c not in ("nombre", "lat", "lon", "hacia_lat", "hacia_lon")})