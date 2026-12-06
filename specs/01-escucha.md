# 01 · Escucha: audio de radio → evento JSON
**Dueña:** Cony · **Bloques:** 1 y 2 · **Riesgo:** el más alto del proyecto. Hay que probarlo en la primera hora.

## Objetivo
Recibir un clip `.wav` con voz de radio y devolver un evento con el formato del contrato (sin `id`), con `emisor` y `lugar_id` corregidos contra listas cerradas y una `confianza` que refleje lo bien que se entendió.

## Archivos
```
scripts/preparar_clips.py   m4a del celular → wav 16 kHz mono + efecto radio
voz/__init__.py
voz/config.py               lee .env (ELEVENLABS_API_KEY, LLM_BASE_URL, LLM_API_KEY, LLM_MODEL)
voz/radio_filtro.py         efecto radio (también lo usa la spec 05)
voz/stt.py                  ElevenLabs Scribe
voz/llm.py                  cliente compatible OpenAI (Mistral / Velum)
voz/prompts/extraer.md      prompt de extracción
voz/normalizar.py           fuzzy match de unidades y lugares + cálculo de confianza
voz/pipeline.py             procesar_clip() y procesar_texto()
voz/probar.py               CLI: python -m voz.probar audio/clips/c01.wav
voz/evaluar.py              CLI: corre todo el guion y muestra aciertos
voz/api.py                  APIRouter: /api/clip, /api/texto, /api/demo/*
data/vocabulario.json
```

## Grabación de clips (sin ffmpeg)
1. Grabar con el celular (Notas de Voz). Voz clara, acento natural, frases cortas, formato "<unidad> a Central" (ver `plan/INVESTIGACION_RADIO.md`). Una voz distinta por unidad si se puede.
2. Pasar los archivos a `audio/crudo/c01.m4a`, `c02.m4a`…
3. `python scripts/preparar_clips.py` hace por cada archivo:
   - `afconvert -f WAVE -d LEI16@16000 -c 1 audio/crudo/c01.m4a /tmp/c01.wav` (`afconvert` viene con macOS)
   - aplica `radio_filtro.aplicar(señal, sr, intensidad)` y guarda `audio/clips/c01.wav`
   - intensidad `normal` para todos; `fuerte` para `c04` (definido en `guion.json` con `"estatica": "fuerte"` opcional)

## `voz/radio_filtro.py`
```python
def aplicar(x: np.ndarray, sr: int, intensidad: str = "normal") -> np.ndarray
def a_wav(x: np.ndarray, sr: int, ruta: str) -> None
```
- Pasa banda Butterworth de orden 4, 300–3000 Hz (`scipy.signal.butter` + `sosfilt`).
- Compresión simple: `np.tanh(x * 2.5)` y normalizar a −1 dBFS.
- Estática: ruido blanco filtrado en la misma banda, a −26 dB (`normal`) o −12 dB (`fuerte`). En `fuerte` además 3 cortes de 150 ms en silencio.
- "Squelch": 120 ms de ruido al inicio y un "kssh" de 80 ms al final.
- Todo en float32 mono; guardar con `soundfile` PCM_16.

## `voz/stt.py`
```python
async def transcribir(ruta_wav: str) -> dict   # {"texto": str, "confianza_stt": float, "palabras": [...]}
```
- `POST https://api.elevenlabs.io/v1/speech-to-text`, header `xi-api-key`.
- multipart: `file`, `model_id` (probar `scribe_v2`; si falla, `scribe_v1`), `language_code=spa`, `tag_audio_events=false`, y **`keyterms`** con la lista de `vocabulario.json` (un campo `keyterms` repetido por término). ⚠️ Verificar en la referencia de la API el nombre y el formato exactos; si da error, probar sin `keyterms` y anotarlo.
- `confianza_stt` = promedio de `exp(logprob)` de las palabras si la respuesta trae `logprob`; si no, `language_probability`; si no hay nada, 0.8.
- Timeout de 20 s. Si falla, lanza `ErrorEscucha` con el mensaje.

## `data/vocabulario.json`
```json
{
  "keyterms": ["Central", "ciento cincuenta y uno", "ciento cuarenta y uno", "sesenta y uno", "conforme", "solicito", "cabeza", "flanco", "eucaliptos", "brigadistas", "CONAF", "Carabineros",
               "diez dos", "Los Aromos", "Las Acacias", "Pasaje 5", "Pasaje 3", "Quebrada El Peumo",
               "Camino La Pólvora", "Rodelillo", "grifo", "flanco norte", "nos replegamos"],
  "claves": {
    "10-0": "llamado estructural", "10-1": "llamado vehicular", "10-2": "incendio de pastizal o forestal",
    "10-3": "rescate", "0-3": "repita lentamente", "6-5": "grifos cercanos", "6-7": "situación controlada", "7-9": "evacuar residentes"
  },
  "nota_claves": "Claves configurables: cada Cuerpo carga las suyas. La demo usa lenguaje claro."
}
```
Las unidades y los lugares **no se duplican aquí**: se leen de `data/lugares.json`.

## `voz/llm.py` + `voz/prompts/extraer.md`
```python
async def extraer_evento(texto: str, contexto: dict) -> dict   # devuelve el JSON crudo del LLM
```
- `POST {LLM_BASE_URL}/chat/completions` con `model=LLM_MODEL` (`mistral-small-latest`), `temperature=0`, `response_format={"type": "json_object"}`, timeout de 15 s.
- El prompt le entrega al LLM:
  1. El esquema del evento (solo los campos que llena: `emisor, receptor, tipo, lugar, lugar_id, detalle, pedido, fuego, personas, confianza_llm`).
  2. **La lista cerrada** de unidades y de lugares (id + nombre + alias), sacada de `lugares.json`. Instrucción: "elige un id de la lista o null; nunca inventes ids".
  3. Las claves radiales del vocabulario.
  4. La lista de tipos con una línea de explicación cada uno (copiar del contrato).
  5. Dos ejemplos completos (c01 y c05 de `eventos_ejemplo.json`).
  6. Instrucción: si el mensaje está entrecortado o no se sabe la ubicación, `lugar_id: null` y `confianza_llm` baja.
- `contexto` trae el estado resumido (posición de cada unidad, foco actual) para ayudar a desambiguar. Opcional: se puede dejar vacío al principio.

## Velum Labs: cuándo y cómo usarlo
Hay dos LLM configurados en `.env`, ambos con API compatible con OpenAI:
- **`LLM_*`**: el principal, usado para extraer el evento de cada clip. Parte con Mistral (`mistral-small-latest`).
- **`LLM2_*`**: el secundario, Velum Labs (`inkling-2-mini`, open source, tokens ilimitados por 24 h).

`voz/llm.py` recibe un perfil: `await extraer_evento(texto, contexto, perfil="principal" | "secundario")`, y una función genérica `await completar(mensajes, perfil, json=True)` que usan las specs 05 y 07.

| Uso | LLM | Por qué |
|---|---|---|
| Iterar el prompt con `evaluar.py` mientras se desarrolla | **Velum** | Ilimitado: se puede correr 50 veces sin gastar los $40 de Mistral |
| Extraer el evento de cada clip en la demo | **El que gane la comparación** (abajo) | Es lo crítico: manda la precisión, después la latencia |
| Respaldo si el principal falla o tarda más de 6 s | **El otro** | La demo no se cae si un proveedor se cae |
| Preguntas abiertas por radio (spec 05, opcional) | **Velum** | Llamadas largas con todo el estado como contexto |
| Resumen escrito del parte (spec 07, opcional) | **Velum** | Texto largo, no es urgente |

**Comparación** (`python -m voz.evaluar --comparar`): corre los 6 clips con los dos perfiles **usando la misma transcripción** (transcribe una sola vez y reutiliza el texto) y muestra:
```
clip | mistral: emisor/tipo/lugar  seg | velum: emisor/tipo/lugar  seg
...
TOTAL  mistral 16/18  1.4 s promedio | velum 17/18  0.9 s promedio
```
**Regla de decisión:** si Velum tiene **igual o más aciertos** y latencia promedio **< 3 s**, Velum pasa a ser el principal (se intercambian los bloques en `.env`) y Mistral queda de respaldo. Si no, al revés.

**Para el pitch**, si gana Velum: "la demo corre con un modelo open source; un Cuerpo de Bomberos podría correrlo en su propio servidor, sin depender de internet ni de un proveedor".

**Antes de integrar, probar compatibilidad** (2 minutos):
```bash
curl -s $LLM2_BASE_URL/chat/completions -H "Authorization: Bearer $LLM2_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"inkling-2-mini","temperature":0,"response_format":{"type":"json_object"},"messages":[{"role":"user","content":"Responde en JSON con emisor y lugar: Ciento cincuenta y uno a Central. En el lugar, Los Aromos con pasaje 5."}]}'
```
- Si rechaza `response_format`, `llm.py` lo omite para ese perfil, pide "responde SOLO con JSON" en el prompt y extrae el primer bloque `{...}` de la respuesta.
- Si responde en inglés o mezcla idiomas, agregar al prompt de sistema "Responde siempre en español".

## `voz/normalizar.py`
```python
def normalizar(crudo: dict, texto: str, confianza_stt: float, lugares: dict) -> dict
```
- `emisor`: si no es un id válido, buscar con `rapidfuzz.process.extractOne` contra ids + `habla` + alias de las unidades (umbral 75). Ojo: Scribe puede escribir "151", "ciento cincuenta y uno" o "150 y 1"; probar los tres. Si no hay match, `null`.
- `lugar_id`: igual contra nombre + alias de lugares (umbral 70). Si el LLM devolvió un id inválido, se intenta con el texto de `lugar`.
- `fuego.lugar_id`, `fuego.hacia` y `personas.lugar_id`: la misma corrección. También valen ids de zonas pobladas.
- `tipo` fuera de la lista → `otro`.
- **Convertir a string** `emisor` y todos los ids antes de validar: Velum devuelve `"emisor": 151` (número) y Mistral `"151"` (texto). Probado el 06-12 a las 02:20.
- **Confianza final** = `min(confianza_stt, confianza_llm)`, y luego:
  - × 0.5 si `emisor` es null
  - × 0.7 si el tipo necesita lugar (`llegada`, `ubicacion`, `avance_fuego`) y `lugar_id` es null
  - × (score_fuzzy / 100) si hubo que corregir con fuzzy
- Completa `fuente: "radio"`, `receptor: "Central"` si falta, `texto_original`, `corregido: false` y `decision: null`.

## `voz/pipeline.py`
```python
async def procesar_clip(ruta_wav, clip_id=None) -> dict:
    stt = await transcribir(ruta_wav)
    return await procesar_texto(stt["texto"], clip_id, confianza_stt=stt["confianza_stt"])

async def procesar_texto(texto, clip_id=None, confianza_stt=0.9) -> dict:
    crudo = await extraer_evento(texto, contexto)
    ev = normalizar(crudo, texto, confianza_stt, lugares)
    ev["clip_id"] = clip_id; ev["audio_url"] = f"/audio/clips/{clip_id}.wav" if clip_id else None
    return ev
```
Si el LLM o el STT fallan, devolver un evento `tipo: "otro"` con `confianza: 0`, el texto disponible y `detalle` con el error. **Nunca lanzar una excepción hacia el servidor.**

**Plan B (declararlo en el pitch):** si Scribe falla con los audios, `procesar_clip` puede usar `texto_esperado` de `guion.json` cuando la variable `.env` `PLAN_B_TEXTO=1` esté activa. El LLM y todo lo demás siguen siendo reales.

## `voz/api.py` (rutas de A, montadas en `server.py`)
- `POST /api/clip`: guarda el archivo subido en `audio/clips/subido_<n>.wav` o usa `clip_id`. Llama a `procesar_clip`, luego a `servicio.registrar_evento`, hace `bus.broadcast` del estado y de la `transcripcion`, y después llama a `agente.reaccionar_evento` (spec 05; mientras no exista, se omite).
- `POST /api/texto`: lo mismo, pero desde texto.
- `POST /api/demo/siguiente`: avanza un puntero en memoria sobre `guion.json`.
  - Paso con `clip_id`: responde `{"clip_id", "audio_url"}` **inmediatamente**, manda `{"tipo": "procesando"}` y lanza el procesamiento con `asyncio.create_task`. El navegador reproduce el audio mientras tanto.
  - Paso `saltar`: llama a `reloj.saltar(minutos)` y responde `{"accion": "saltar"}`.
  - Paso `aprobar`: responde `{"accion": "aprobar"}` (lo hace la operadora en la UI; el puntero solo avanza).
- `POST /api/demo/reiniciar`: puntero a 0.
- **Demo corta (mesa, ~90 s) y demo larga (final, ~3 min):** con `DEMO_MODO=corta` en `.env`, `/api/demo/siguiente` salta los pasos que no tengan `"corta": true` en `guion.json`. La corta es: c01 → c03 → saltar → c05 → aprobar.

## Criterios de aceptación
1. `python -m voz.probar audio/clips/c01.wav` imprime la transcripción, el JSON del evento y el tiempo de cada etapa.
2. `python -m voz.evaluar` corre los 6 clips y muestra una tabla `clip | emisor ok | tipo ok | lugar ok | confianza | segundos`. **Meta: ≥ 5 de 6 con emisor y lugar correctos, y c04 con confianza < 0.6.**
3. Latencia por clip (STT + LLM) < 4 s en promedio.
4. Con `PLAN_B_TEXTO=1` todo funciona sin llamar a Scribe.
5. Ninguna excepción llega al servidor: un archivo corrupto devuelve un evento `otro` con confianza 0.

## Plan de tareas (una sesión de Sonnet por tarea)
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 1 (01:30) | `voz/config.py`, `voz/radio_filtro.py`, `scripts/preparar_clips.py` | "Implementa las secciones Grabación de clips y radio_filtro de specs/01-escucha.md. Prueba con audio/crudo/c01.m4a." |
| 2 | 1 (01:50) | `voz/stt.py` + `voz/probar.py` solo con STT. **Probar con 2 clips reales, con y sin estática.** | "Implementa voz/stt.py y un voz/probar.py que solo transcriba. Verifica el nombre del parámetro keyterms en la doc de ElevenLabs." |
| — | 02:15 | **Decisión:** ¿Scribe entiende bien? Sí → grabar el resto. No → bajar la estática, probar sin keyterms, o plan B. | — |
| 3 | 1–2 | `data/vocabulario.json` + `voz/llm.py` (con perfiles principal y secundario) + `voz/prompts/extraer.md`. Antes, probar el curl de Velum. | "Implementa voz/llm.py con los dos perfiles y el prompt según specs/01 (incluida la sección Velum Labs). Prueba con el texto_esperado de c01 y c05 en ambos perfiles." |
| 4 | 2 (03:00) | `voz/normalizar.py` + `voz/pipeline.py` + `probar.py` completo | "Implementa normalizar y pipeline según specs/01 y extiende voz/probar.py." |
| 5 | 2 | `voz/evaluar.py` con `--comparar`; iterar el prompt **con Velum**; decidir el LLM principal con la regla de decisión | "Implementa voz/evaluar.py según el criterio 2 y la sección Velum Labs de specs/01, con la opción --comparar. Córrelo y aplica la regla de decisión." |
| 5b | 2 | Respaldo: si el principal falla o tarda > 6 s, reintentar con el secundario | "Agrega a voz/llm.py el respaldo automático al perfil secundario según specs/01." |
| 6 | 2 (04:00) | `voz/api.py` y conectarlo a `server.py` (coordinar con Christel) | "Implementa voz/api.py según specs/01 y specs/00 §5. Móntalo en server.py con app.include_router." |

## Fuera de alcance
Streaming, diarización, detección automática de idioma, micrófono en vivo.
