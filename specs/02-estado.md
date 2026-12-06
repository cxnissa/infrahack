# 02 · Estado de la emergencia + servidor
**Dueña:** Compañera · **Bloques:** 1 y 2 · **Dificultad:** media, pero muy predecible. Es Python puro con tests: si el test pasa, está bien.

## Objetivo
Guardar eventos en SQLite, calcular el estado de la emergencia a partir de ellos y servirlo por HTTP y WebSocket al mapa.

## La idea en una frase
> El estado **no se guarda**: se calcula cada vez con `construir_estado(eventos, ahora)`. Son menos de 100 eventos, así que recalcular todo toma milisegundos.

## Archivos
```
bus.py                  WebSocket + eventos internos (código en el contrato §6)
server.py               FastAPI: rutas de B + monta voz/api.py si existe + loop de 1 s
estado/__init__.py
estado/config.py        umbrales y rutas (contrato §7)
estado/reloj.py         hora simulada
estado/db.py            SQLite: guardar, listar, actualizar, borrar todo
estado/geo.py           distancia en metros (haversine) + buscar coordenadas por id
estado/motor.py         construir_estado(eventos, ahora, lugares) → estado (FUNCIÓN PURA)
estado/servicio.py      lo que usan el servidor y la voz (contrato §6)
tests/conftest.py       lugares de prueba con coordenadas inventadas
tests/test_motor.py
tests/test_servicio.py
```

## `estado/reloj.py`
```python
T0 = datetime(2026, 12, 6, 15, 40, 0)
_inicio_real = time.monotonic(); _saltos = timedelta(0)

def ahora() -> datetime: return T0 + timedelta(seconds=time.monotonic() - _inicio_real) + _saltos
def saltar(minutos: float) -> None
def reiniciar() -> None
def fijar(dt: datetime) -> None      # solo para tests
```

## `estado/db.py`
- Archivo `canal0.db` (está en `.gitignore`). Tabla única: `eventos(id TEXT PRIMARY KEY, n INTEGER, t TEXT, json TEXT)`.
- `n` es un número correlativo que define el orden. El id es `f"ev_{n:04d}"`.
- Funciones: `guardar(ev) -> ev`, `listar() -> list[dict]` (ordenados por `n`), `obtener(id)`, `actualizar(id, ev)`, `borrar_todo()`.
- Usar `sqlite3` de la librería estándar con `check_same_thread=False`. No usar un ORM.

## `estado/geo.py`
```python
def distancia_m(lat1, lon1, lat2, lon2) -> float          # haversine
def coords(lugar_id: str, lugares: dict) -> tuple | None # busca en lugares, grifos y zonas_pobladas
```

## `estado/motor.py`: el corazón
```python
def construir_estado(eventos: list[dict], ahora: datetime, lugares: dict) -> dict
```
Recorre los eventos en orden y arma el Estado del contrato §2:
1. **Unidades**: parten desde `lugares["unidades"]` con `estado: "sin_reporte"`, sin posición y con `ultimo_reporte: null`. **Solo se incluyen en el resultado las que ya hablaron.**
2. Por cada evento cuyo `emisor` sea una unidad conocida:
   - `ultimo_reporte = t`
   - si trae `lugar_id` con coordenadas: actualizar `lugar_id`, `lat` y `lon`
   - según `tipo`: `en_ruta` → `en_ruta`; `llegada` → `en_lugar`; `retirada` → `retirada`; si la unidad estaba `sin_reporte` y el tipo es otro, pasa a `en_lugar`
3. **Pedido** (`ev.pedido` no nulo):
   - `estado == "pendiente"` → nuevo pedido `ped_<n>` con emisor, recurso, lugar_id y t
   - `estado == "atendido"` → cerrar el pedido **pendiente más antiguo** del mismo recurso (si no hay, ignorar)
4. **Fuego** (`ev.fuego` no nulo): crear o actualizar `foco_1` con lugar_id, coordenadas, hacia (+ coordenadas), intensidad y t.
5. **Personas** (`ev.personas` no nulo): agregar `per_<n>` si no existe ya una con el mismo `lugar_id`.
6. **Decisiones** (`tipo == "decision"`): guardar en un dict `decisiones[sugerencia_id] = accion`. Lo usa la spec 04.
7. Al final, con `ahora`:
   - `min_sin_reporte` de cada unidad = (ahora − ultimo_reporte) en minutos, con 1 decimal
   - `min_esperando` de cada pedido pendiente
   - `reloj = ahora.isoformat(timespec="seconds")`
   - `eventos` = los últimos 30, el más nuevo primero
   - `alertas = []`, `sugerencias = []` y `alerta: null` en unidades y pedidos (**los llena la spec 04 llamando a `reglas.aplicar(estado, decisiones, ahora, lugares)` aquí al final**)

Un `lugar_id` sin coordenadas no rompe nada: se ignora la posición y se deja un `print` de aviso.

## `estado/servicio.py`
Implementa las funciones del contrato §6:
- `registrar_evento(ev)`: copia el evento, pone `t = reloj.ahora()` si no viene, guarda en la base y devuelve el evento con `id`.
- `estado_actual()`: `construir_estado(db.listar(), reloj.ahora(), lugares())`.
- `corregir_evento(id, cambios)`: mezcla los cambios, pone `corregido: true` y actualiza.
- `decidir_sugerencia(id, accion)`: registra un evento `tipo: "decision"` con `fuente: "operadora"` y devuelve la sugerencia ya actualizada (buscarla en `estado_actual()["sugerencias"]`).
- `alertas_nuevas()`: compara los ids de `estado_actual()["alertas"]` con un `set` en memoria de los ya vistos y devuelve solo las nuevas.
- `lugares()`: carga `data/lugares.json` una vez y lo guarda en caché.
- `reset()`: `db.borrar_todo()`, `reloj.reiniciar()` y limpiar el set de alertas vistas.

## `server.py`
- FastAPI. Monta `/audio` y `/web` como archivos estáticos; `GET /` devuelve `web/index.html`.
- Implementa las rutas de B del contrato §5. Después de cada cambio: `await bus.broadcast({"tipo": "estado", "estado": servicio.estado_actual()})`.
- `GET /ws`: acepta la conexión, la agrega a `bus._clientes`, manda el estado actual y espera hasta que se desconecte.
- **Loop de 1 s** (`@app.on_event("startup")` + `asyncio.create_task`): broadcast del estado; por cada alerta de `servicio.alertas_nuevas()`, `await bus.emitir("alerta_nueva", alerta)`.
- Después de `decidir_sugerencia`: `await bus.emitir("decision", sugerencia)`.
- Monta la voz solo si existe:
  ```python
  try:
      from voz.api import router as voz_router
      app.include_router(voz_router)
  except ImportError as e:
      print("voz no disponible todavía:", e)
  ```
- Arranque: `python server.py` → `uvicorn.run(app, host="0.0.0.0", port=PORT)`.

## Tests (`pytest`)
`tests/conftest.py` define un `lugares` de prueba con **todos los ids obligatorios** del contrato §3 y coordenadas inventadas pero coherentes: `pasaje_5` a ~350 m del centro de `villa_alto_aromos` (radio 120 m), `quebrada_peumo` a ~600 m, `grifo_2` a ~60 m de `acacias_p3` y los otros grifos a más de 300 m.

`tests/test_motor.py`, con los 7 eventos de `data/eventos_ejemplo.json`:
- Después del evento 1: B-3 `en_lugar` en `aromos_p5`, 1 foco en `quebrada_peumo` hacia `pasaje_5`, 1 pedido de agua pendiente.
- Después del evento 2: F-1 `en_ruta`.
- Con `ahora = 15:50:00` y los eventos 1–3: B-3 `min_sin_reporte == 9.0`, B-5 `== 7.0`.
- Después del evento 5: el foco en `pasaje_5` hacia `villa_alto_aromos`, intensidad `alto`; 1 persona en riesgo; B-3 en `aromos_acacias`.
- Después del evento 7: el pedido de agua `atendido`; F-1 `en_lugar` en `flanco_norte`.
- El evento 4 (emisor B-3, sin lugar) actualiza `ultimo_reporte` de B-3 pero no su posición.
- Un evento con `emisor: null` no rompe nada.

`tests/test_servicio.py` (con una base temporal, usando `tmp_path` y monkeypatch de la ruta):
- `registrar_evento` asigna `ev_0001`, `ev_0002`…
- `reloj.saltar(6)` adelanta `estado_actual()["reloj"]` 6 minutos.
- `reset()` deja el estado vacío.

## Criterios de aceptación
1. `pytest` pasa completo.
2. `python server.py` arranca; `curl -X POST localhost:8000/api/evento -H 'Content-Type: application/json' -d @<evento>` cambia lo que devuelve `GET /api/estado`.
3. Un script `python -m estado.cargar_ejemplo` manda los 7 eventos de ejemplo al servidor uno por uno, con 2 s de pausa (sirve para probar el mapa sin la voz).

## Plan de tareas (una sesión de Sonnet por tarea)
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 1 (01:30) | `bus.py`, `estado/config.py`, `estado/reloj.py`, `server.py` mínimo (`/`, `/api/estado` vacío, `/ws`, estáticos) | "Lee specs/00 y specs/02. Implementa la tarea 1: bus.py, config, reloj y un server.py mínimo que arranque." |
| 2 | 1 (02:00) | (pasa a la spec 03, tareas 1–2: mapa con lugares) | — |
| 3 | 2 (03:00) | `estado/geo.py` + `estado/motor.py` + `tests/conftest.py` + `tests/test_motor.py` | "Implementa geo.py, motor.py y sus tests según specs/02. Corre pytest hasta que pase." |
| 4 | 2 (03:45) | `estado/db.py` + `estado/servicio.py` + `tests/test_servicio.py` | "Implementa db.py y servicio.py según specs/02 y el contrato §6. Corre pytest." |
| 5 | 2 (04:10) | Rutas completas de B en `server.py` + loop de 1 s + `estado/cargar_ejemplo.py` | "Completa server.py con todas las rutas de B del contrato §5 y el loop de 1 s. Agrega estado/cargar_ejemplo.py." |

**Si algo no se entiende:** pregúntale a Sonnet "explícame qué hace esta función con un ejemplo" antes de seguir. Si un test falla dos veces seguidas, avísale a Cony.
