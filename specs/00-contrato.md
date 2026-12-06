# 00 · Contrato

**Este archivo es el acuerdo entre las dos mitades.** Si algo aquí cambia, se avisa a la otra antes de hacer commit.

Idea central: **el estado nunca se guarda, se calcula.** En SQLite solo hay una lista de eventos. El estado de la emergencia es `construir_estado(eventos, ahora)`, una función pura. Así la caja negra sale gratis, las correcciones son triviales y todo se puede probar sin servidor.

---

## 1. Evento
Todo lo que pasa es un evento: lo que dice una unidad por radio, lo que dice el agente y lo que decide la operadora.

```json
{
  "id": "ev_0001",
  "t": "2026-12-06T15:41:10",
  "fuente": "radio",
  "emisor": "151",
  "receptor": "Central",
  "tipo": "llegada",
  "lugar": "Los Aromos con Pasaje 5",
  "lugar_id": "aromos_p5",
  "detalle": "fuego avanzando hacia pasaje 5, piden apoyo de agua",
  "pedido":   {"recurso": "agua", "estado": "pendiente"},
  "fuego":    {"lugar_id": "quebrada_peumo", "hacia": "pasaje_5", "intensidad": "medio"},
  "personas": null,
  "confianza": 0.82,
  "texto_original": "Ciento cincuenta y uno a Central. En el lugar...",
  "clip_id": "c01",
  "audio_url": "/audio/clips/c01.wav",
  "decision": null,
  "corregido": false
}
```

| Campo | Valores | Quién lo pone |
|---|---|---|
| `id` | `ev_0001`… | el motor al guardar |
| `t` | ISO sin zona horaria, **hora simulada** | el motor (`reloj.ahora()`) si viene vacío |
| `fuente` | `radio` · `agente` · `operadora` | quien crea el evento |
| `emisor` | id de unidad (`151`, `141`, `61`), `Central` o `null` si no se entendió | LLM + corrección |
| `tipo` | ver tabla abajo | LLM |
| `lugar_id` | un id de `data/lugares.json` o `null` | LLM + fuzzy match |
| `pedido` | `{"recurso": "agua\|refuerzo\|ambulancia\|carabineros\|otro", "estado": "pendiente\|atendido"}` o `null` | LLM |
| `fuego` | `{"lugar_id", "hacia": id\|null, "intensidad": "bajo\|medio\|alto"}` o `null` | LLM |
| `personas` | `{"lugar_id", "detalle"}` o `null` | LLM |
| `confianza` | 0.0 a 1.0 | pipeline de escucha |
| `decision` | solo en tipo `decision`: `{"sugerencia_id", "accion": "aprobar\|descartar"}` | operadora |

**Tipos de evento**

| tipo | Qué significa | Efecto en el estado |
|---|---|---|
| `en_ruta` | la unidad va en camino | unidad.estado = `en_ruta` |
| `llegada` | llegó al lugar | unidad.estado = `en_lugar` |
| `ubicacion` | reporta dónde está | actualiza posición |
| `pedido` | pide un recurso | agrega pedido `pendiente` |
| `alerta_personas` | hay personas en riesgo | agrega persona en riesgo |
| `avance_fuego` | el fuego se movió o creció | actualiza el foco |
| `confirmacion` | confirma algo (incluye "recibido el agua") | si trae `pedido.estado = atendido`, cierra el pedido pendiente más antiguo de ese recurso |
| `pregunta` | pregunta algo a Central | nada (el agente responde) |
| `retirada` | se retira | unidad.estado = `retirada` |
| `mensaje_agente` | lo que dijo el agente por radio (`fuente: agente`) | nada |
| `decision` | la operadora aprueba o descarta una sugerencia (`fuente: operadora`) | cambia el estado de la sugerencia |
| `otro` | no calza en nada | nada |

**Reglas que aplican a cualquier evento de una unidad** (cuando `emisor` es una unidad conocida):
1. Actualiza `ultimo_reporte` de la unidad a `t`.
2. Si trae `lugar_id`, la unidad pasa a esa posición.
3. Si trae `pedido`, `fuego` o `personas`, se aplican **además** del efecto de su `tipo`. Un mismo mensaje de radio puede traer llegada + fuego + pedido.

## 2. Estado (lo que se manda al mapa)
```json
{
  "reloj": "2026-12-06T15:50:00",
  "unidades": [
    {"id": "151", "nombre": "Unidad 151 (15ª Cía., Rodelillo)", "tipo": "bomba", "estado": "en_lugar",
     "lugar_id": "aromos_p5", "lat": -33.05, "lon": -71.58,
     "ultimo_reporte": "2026-12-06T15:41:10", "min_sin_reporte": 8.8, "alerta": "roja"}
  ],
  "focos": [
    {"id": "foco_1", "lugar_id": "pasaje_5", "lat": -33.05, "lon": -71.58,
     "hacia": "villa_alto_aromos", "hacia_lat": -33.05, "hacia_lon": -71.58,
     "intensidad": "alto", "t": "2026-12-06T15:52:40"}
  ],
  "pedidos": [
    {"id": "ped_1", "emisor": "151", "recurso": "agua", "lugar_id": "aromos_p5",
     "estado": "pendiente", "t": "2026-12-06T15:41:10", "min_esperando": 8.8, "alerta": "roja"}
  ],
  "personas": [
    {"id": "per_1", "lugar_id": "villa_alto_aromos", "lat": -33.05, "lon": -71.58,
     "detalle": "vecinos en las casas de arriba", "t": "2026-12-06T15:52:40"}
  ],
  "alertas": [
    {"id": "silencio_151_2026-12-06T15:41:10", "tipo": "silencio", "nivel": "roja",
     "texto": "151 sin reportar hace 8 min", "ref": "151"}
  ],
  "sugerencias": [
    {"id": "evac_villa_alto_aromos", "tipo": "evacuacion", "zona_id": "villa_alto_aromos",
     "distancia_m": 140, "estado": "pendiente",
     "texto_borrador": "ALERTA SIMULADA · Evacúe Villa Alto Los Aromos. Incendio forestal a 140 m. Punto de encuentro: Cancha Rodelillo."}
  ],
  "eventos": ["... los últimos 30 eventos, más nuevo primero ..."]
}
```
- **Un solo foco** en la demo (`foco_1`): cada `fuego` lo mueve. Si queda tiempo, se permiten varios.
- `alertas` y `sugerencias` las calcula `estado/reglas.py` (spec 04). Antes de la spec 04 van vacías.
- Los ids de alertas son **deterministas**: la misma situación da el mismo id. Así se sabe cuándo una alerta es nueva.

## 3. Datos fijos (`data/`)
**`data/lugares.json`** (se arma con `scripts/armar_lugares.html`: vista satelital con marcas arrastrables y botón "Copiar lugares.json"):
```json
{
  "centro": [-33.054, -71.583],
  "zoom": 16,
  "lugares": [
    {"id": "aromos_p5", "nombre": "Los Aromos con Pasaje 5", "tipo": "cruce",
     "lat": 0, "lon": 0, "alias": ["aromos pasaje cinco", "los aromos con el cinco"]}
  ],
  "grifos": [
    {"id": "grifo_1", "nombre": "Grifo Los Aromos 1200", "lat": 0, "lon": 0}
  ],
  "zonas_pobladas": [
    {"id": "villa_alto_aromos", "nombre": "Villa Alto Los Aromos", "lat": 0, "lon": 0,
     "radio_m": 120, "habitantes_aprox": 300, "punto_encuentro": "Cancha Rodelillo"}
  ],
  "unidades": [
    {"id": "151", "nombre": "Unidad 151 (15ª Cía., Rodelillo)", "tipo": "bomba", "habla": "ciento cincuenta y uno", "alias": ["ciento cincuenta y uno", "uno cinco uno"]},
    {"id": "141", "nombre": "Unidad 141 (14ª Cía.)", "tipo": "bomba", "habla": "ciento cuarenta y uno", "alias": ["ciento cuarenta y uno"]},
    {"id": "61", "nombre": "Unidad 61 (forestal)", "tipo": "forestal", "habla": "sesenta y uno", "alias": ["sesenta y uno", "la forestal"]}
  ]
}
```
✅ Ya armado por el equipo (`data/lugares.json`) sobre la vista satelital de Rodelillo.

**Ids obligatorios** (el guion y los tests los usan; las coordenadas se eligen en el mapa):

| id | nombre | tipo |
|---|---|---|
| `quebrada_peumo` | Quebrada El Peumo | quebrada (foco inicial, borde de bosque) |
| `aromos_p5` | Los Aromos con Pasaje 5 | cruce |
| `pasaje_5` | Pasaje 5 | calle (entre la quebrada y la villa) |
| `aromos_acacias` | Los Aromos con Las Acacias | cruce |
| `acacias_p3` | Las Acacias con Pasaje 3 | cruce |
| `camino_polvora` | Camino La Pólvora | calle (acceso de 61) |
| `flanco_norte` | Flanco norte de la quebrada | punto |
| `villa_alto_aromos` | Villa Alto Los Aromos | zona poblada: centro a ~350 m de `pasaje_5` y a más de 500 m de `quebrada_peumo`, radio 120 m |
| `grifo_1`, `grifo_2`, `grifo_3` | grifos | grifos (uno cerca de `acacias_p3`) |

Si prefieren usar nombres reales de calles que se ven en el mapa, se puede (son datos públicos), pero **los ids no cambian**.

**`data/vocabulario.json`** (Cony): `keyterms` para Scribe, claves radiales y frases típicas. Ver spec 01.

**`data/guion.json`** (Cony): los pasos de la demo. Ver spec 01.

## 4. Mensajes por WebSocket (`/ws`, servidor → navegador)
```json
{"tipo": "estado", "estado": { ...Estado... }}
{"tipo": "procesando", "clip_id": "c01", "audio_url": "/audio/clips/c01.wav"}
{"tipo": "transcripcion", "clip_id": "c01", "texto": "Ciento cincuenta y uno a Central...", "evento_id": "ev_0003"}
{"tipo": "radio", "id": "ev_0004", "de": "Central", "para": "151", "texto": "Central a 151. Sin reporte hace 9 minutos. Indique ubicación y estado de su personal.", "audio_url": "/audio/out/ab12.wav", "motivo": "silencio"}
{"tipo": "error", "mensaje": "No se pudo transcribir c04"}
```
- `estado` se manda **después de cada cambio y cada 1 segundo** (para que corran los minutos sin reporte).
- `motivo` de radio: `respuesta` · `repita` · `silencio` · `evacuacion`.
- El navegador **reproduce** el `audio_url` de los mensajes `radio`.

## 5. API HTTP
| Método y ruta | Dueña | Qué hace |
|---|---|---|
| `GET /` | B | sirve `web/index.html` |
| `GET /api/estado` | B | estado actual |
| `POST /api/evento` | B | registra un evento JSON tal cual (pruebas y plan B) |
| `POST /api/eventos/{id}/corregir` | B | body `{campos...}`; corrige un evento y recalcula |
| `POST /api/sugerencias/{id}/aprobar` | B | crea evento `decision` aprobar |
| `POST /api/sugerencias/{id}/descartar` | B | crea evento `decision` descartar |
| `POST /api/reloj/saltar` | B | body `{"minutos": 6}` |
| `POST /api/reset` | B | borra eventos y reinicia reloj |
| `GET /api/linea_de_tiempo` | B | todos los eventos en orden (spec 07) |
| `POST /api/clip` | A | multipart `archivo` o JSON `{"clip_id": "c01"}`; escucha y registra |
| `POST /api/texto` | A | `{"texto": "...", "clip_id": null}`; solo LLM (plan B) |
| `POST /api/demo/siguiente` | A | toma el siguiente paso de `guion.json`, responde `{clip_id, audio_url}` al tiro y procesa en segundo plano |
| `POST /api/demo/reiniciar` | A | vuelve al paso 1 del guion |
| `GET /audio/...` | B | archivos estáticos de `audio/` |
| `GET /ws` | B | WebSocket |

## 6. Interfaces Python (cómo se llaman las mitades)
**B expone** en `estado/servicio.py`:
```python
def registrar_evento(ev: dict) -> dict          # pone id y t, guarda, recalcula; devuelve el evento guardado
def estado_actual() -> dict                       # Estado completo a reloj.ahora()
def corregir_evento(ev_id: str, cambios: dict) -> dict
def decidir_sugerencia(sug_id: str, accion: str) -> dict   # "aprobar" | "descartar"
def alertas_nuevas() -> list[dict]                # alertas que no existían en la llamada anterior
def lugares() -> dict                             # data/lugares.json cargado
def reset() -> None
```
y en `estado/reloj.py`: `ahora() -> datetime`, `saltar(minutos)`, `reiniciar()`.

**A expone** en `voz/`:
```python
async def procesar_clip(ruta_wav: str, clip_id: str | None) -> dict    # voz/pipeline.py → evento SIN id
async def procesar_texto(texto: str, clip_id: str | None) -> dict      # voz/pipeline.py
async def reaccionar_evento(ev: dict, estado: dict) -> list[dict]      # voz/agente.py → mensajes de radio
async def reaccionar_alerta(alerta: dict, estado: dict) -> list[dict]  # voz/agente.py
async def anunciar_decision(sugerencia: dict) -> list[dict]           # voz/agente.py
```
Cada mensaje de radio que devuelve el agente ya viene con `texto`, `para`, `motivo` y `audio_url`. Quien lo recibe lo registra como evento `mensaje_agente` y lo manda por WebSocket como `{"tipo": "radio", ...}`.

**`bus.py` (compartido, lo crea B en la tarea 1 de la spec 02):**
```python
_clientes: set = set()          # WebSockets conectados
_handlers: dict[str, list] = {} # nombre → funciones async

def on(nombre: str, fn): _handlers.setdefault(nombre, []).append(fn)
async def emitir(nombre: str, data: dict):
    for fn in _handlers.get(nombre, []):
        await fn(data)
async def broadcast(msg: dict): ...   # manda a todos los WebSockets, ignora los caídos
```
Nombres de eventos del bus:
- `alerta_nueva` (data = alerta): lo emite el loop de 1 s del servidor (B). A lo escucha para llamar unidades en silencio.
- `decision` (data = sugerencia ya decidida): lo emite B al aprobar o descartar. A lo escucha para anunciar la evacuación por radio.

Así **ninguna mitad bloquea a la otra**: B prueba con `POST /api/evento` y `data/eventos_ejemplo.json`; A prueba con `python -m voz.probar` sin servidor.

## 7. Reloj de la demo
- La hora simulada parte en `2026-12-06T15:40:00` y avanza a velocidad real.
- `POST /api/reloj/saltar {"minutos": 6}` adelanta el reloj (tecla **S** en el mapa). Así "151 sin reportar hace 8 min" aparece en segundos.
- Umbrales (en `estado/config.py`): `SILENCIO_AMARILLA_MIN = 5`, `SILENCIO_ROJA_MIN = 8`, `PEDIDO_ROJA_MIN = 5`, `EVAC_UMBRAL_M = 200`, `CONFIANZA_MIN = 0.6`.

## 8. Escenario de la demo (resumen; el detalle está en `data/guion.json`)
Incendio forestal en la Quebrada El Peumo, Rodelillo, Valparaíso. Tarde de verano, viento. Unidades: **151, 141, 61** y **Central** (operadora + agente).

**Cómo hablan** (ver `plan/INVESTIGACION_RADIO.md`): Valparaíso nombra sus carros con números (la 15ª Compañía cubre Rodelillo → 151). Formato de llamada: "<unidad> a Central", sin "cambio". Las claves radiales son **configurables**: si esto se integra con un Cuerpo de Bomberos, cada Cuerpo carga las suyas en `vocabulario.json`. En la demo casi no usamos claves: todo va en lenguaje claro.

`habla` en cada unidad es cómo se pronuncia; el agente usa ese texto para el TTS ("Central a ciento cincuenta y uno").

| Paso | Quién | Qué pasa en pantalla |
|---|---|---|
| c01 | 151 llega a Los Aromos con Pasaje 5: el fuego avanza hacia el pasaje 5 y pide agua | aparecen el carro, el foco y el pedido |
| c02 | 61 en ruta por Camino La Pólvora | 61 en camino |
| c03 | 141 en Las Acacias con Pasaje 3: "¿grifo más cercano?" | **el agente responde por radio** |
| tecla S | +6 min | 151 en rojo → **el agente llama a 151** |
| c04 | 151 con mucho ruido, no se entiende | confianza baja → **"151, repita ubicación"** |
| c05 | 151: se repliegan, el fuego cruzó el pasaje 5 hacia la villa, hay vecinos y un adulto mayor; pide evacuación y Carabineros | foco se mueve, personas en riesgo, pedido de Carabineros, **sugerencia de evacuación** |
| clic | la operadora aprueba | **el agente anuncia la evacuación por radio** |
| c06 | 61 en el flanco norte, conectado al grifo, "el agua está llegando a 151" | pedido atendido |
| Claude Desktop | "¿qué pedidos siguen pendientes?" | responde vía MCP: Carabineros, pedido por la 151 |
