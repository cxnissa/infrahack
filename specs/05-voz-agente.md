# 05 · El agente habla por radio
**Dueña:** Cony · **Bloque:** 3 · Es la parte que hace decir "wow" y la que compite por el premio de **mejor uso de ElevenLabs**.

## Objetivo
Que Central hable como un compañero más: responde preguntas, pide que repitan, llama a las unidades que no reportan y anuncia la evacuación cuando la operadora la aprueba. Todo con voz real de ElevenLabs que **suena a radio**.

## Archivos
```
voz/tts.py          ElevenLabs TTS → wav con filtro radio (y caché)
voz/agente.py       decide qué decir (reglas + plantillas; el LLM es opcional)
voz/api.py          (de la spec 01) se agregan los handlers del bus
audio/out/          wav generados (en .gitignore)
```

## `voz/tts.py`
```python
async def hablar(texto: str) -> str     # devuelve audio_url, p. ej. "/audio/out/3fa9c1.wav"
```
- `POST https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}?output_format=pcm_16000`
  - body: `{"text": texto, "model_id": "eleven_flash_v2_5", "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}`. Si la voz suena rara en español, probar `eleven_multilingual_v2`.
  - la respuesta es PCM 16-bit little-endian mono a 16 kHz: `np.frombuffer(b, dtype=np.int16).astype(np.float32) / 32768`
- Pasar por `radio_filtro.aplicar(x, 16000, "normal")` y agregar al final un **pitido de cambio**: un tono de 1000 Hz por 120 ms a −12 dB.
- Nombre del archivo = `sha1(voice_id|modelo|texto)[:10].wav` (si cambia la voz, se genera de nuevo). **Si ya existe, no se llama a la API** (caché: las frases de la demo salen al instante y se ahorran créditos).
- Si falla la API: devolver `None`. El mensaje igual se muestra como texto en el panel de radio.
- **Elegir la voz** en la Voice Library de ElevenLabs: español latino, tono sereno de operadora. Probar 2 o 3 voces y guardar el id en `.env`.

## `voz/agente.py`
Reglas deterministas con plantillas: son rápidas, predecibles y no fallan en la demo. Formato de llamada de Valparaíso: **"Central a `{u}`"**, sin "cambio" (ver `plan/INVESTIGACION_RADIO.md`). En el **texto para el TTS**, `{u}` se reemplaza por el campo `habla` de la unidad ("ciento cincuenta y uno"); en pantalla se muestra el id ("151").

```python
async def reaccionar_evento(ev, estado) -> list[dict]
async def reaccionar_alerta(alerta, estado) -> list[dict]
async def anunciar_decision(sugerencia) -> list[dict]
```
Cada mensaje: `{"texto", "para", "motivo", "audio_url"}`.

| Situación | Condición | Frase |
|---|---|---|
| **Repita** | evento de radio con `confianza < 0.6` | emisor conocido: "Central a `{u}`, mensaje entrecortado. Repita lentamente su ubicación." · sin emisor: "Central a unidad que llama, mensaje entrecortado. Repita identificación." |
| **Grifo más cercano** | `tipo == "pregunta"` y el texto contiene "grifo" | "Central a `{u}`, conforme. Grifo más cercano en `{nombre_grifo}`, `{d}` metros al `{rumbo}` de su posición." Usar `lugar_id` del evento o la última posición de la unidad, y `geo.distancia_m` contra `lugares["grifos"]`. Redondear a 10 m. `rumbo` = norte, sur, oriente o poniente según la diferencia mayor de lat/lon. |
| **Dónde está X** | pregunta con un id de unidad en el texto | "Central a `{u}`. La `{X}` reportó por última vez en `{lugar}` hace `{n}` minutos." |
| **Pedidos** | pregunta con "pedido" o "pendiente" | "Central a `{u}`. Pedidos pendientes: `{lista}`." |
| **Otra pregunta** | cualquier otra | "Central a `{u}`, conforme, consulta en curso." (la operadora responde). Opcional, si sobra tiempo: responder con `llm.completar(..., perfil="secundario")` (Velum) usando el estado como contexto. |
| **Acuse de pedido** | `ev.pedido.estado == "pendiente"` | "Central a `{u}`, conforme, pedido de `{recurso}` recibido." (corto, para que se note que el agente escucha) |
| **Silencio** | alerta `tipo == "silencio"` | "Central a `{u}`… Central a `{u}`. Sin reporte hace `{n}` minutos. Indique ubicación y estado de su personal." |
| **Evacuación** | decisión `aprobada` | "Central a todas las unidades. Se emite alerta de evacuación para `{zona}`. Punto de encuentro: `{punto}`." |

- Si un evento dispara más de una regla, se aplica **solo una** con esta prioridad: repita > pregunta > acuse.
- Los eventos con `fuente: "agente"` u `"operadora"` **nunca** disparan respuestas (así se evitan loops).

## Conexión en `voz/api.py`
```python
async def _emitir_mensajes(mensajes):
    for m in mensajes:
        ev = servicio.registrar_evento({"fuente": "agente", "emisor": "Central", "receptor": m["para"],
                                        "tipo": "mensaje_agente", "texto_original": m["texto"],
                                        "audio_url": m["audio_url"], "confianza": 1.0, "detalle": m["motivo"]})
        await bus.broadcast({"tipo": "radio", "id": ev["id"], "de": "Central", **m})
    await bus.broadcast({"tipo": "estado", "estado": servicio.estado_actual()})

# después de registrar un evento de radio (spec 01):
await _emitir_mensajes(await agente.reaccionar_evento(ev, servicio.estado_actual()))

bus.on("alerta_nueva", lambda a: _emitir_mensajes_desde_alerta(a))
bus.on("decision", lambda s: _emitir_mensajes_desde_decision(s))
```
(Los lambdas tienen que devolver la corrutina; Sonnet puede escribirlos como `async def`.)

**Ritmo:** esperar ~1,5 s antes de que el agente responda (`asyncio.sleep`), para que no se pise con el final del clip que se está escuchando en el navegador.

## Pre-generar la demo
`python -m voz.pregenerar` llama a `hablar()` con todas las frases que el guion va a disparar (grifo de c03, silencio de 151, repita de c04, evacuación). Correrlo antes de presentar: con la caché, la demo funciona aunque ElevenLabs esté lento.

## Criterios de aceptación
1. `python -c "import asyncio; from voz.tts import hablar; print(asyncio.run(hablar('Central a ciento cincuenta y uno. Sin reporte hace nueve minutos. Indique ubicación y estado de su personal.')))"` genera un wav que **suena a radio**.
2. En la demo, c03 → en < 3 s se escucha la respuesta del grifo correcto.
3. Tecla S → en < 3 s se escucha "Central a ciento cincuenta y uno… Sin reporte hace nueve minutos".
4. c04 → "Central a ciento cincuenta y uno, mensaje entrecortado. Repita lentamente su ubicación".
5. Aprobar la evacuación → se escucha el anuncio.
6. Ningún mensaje del agente dispara otro mensaje del agente.

## Plan de tareas
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 3 (04:55) | `voz/tts.py` + elegir voz | "Lee specs/05. Implementa voz/tts.py con caché y el pitido final. Usa voz/radio_filtro.py." |
| 2 | 3 (05:20) | `voz/agente.py` (repita, grifo, acuse, silencio, evacuación) | "Implementa voz/agente.py según la tabla de specs/05. Agrega tests simples con eventos de data/eventos_ejemplo.json." |
| 3 | 3 (05:45) | Conectar en `voz/api.py` con el bus + `voz/pregenerar.py` | "Conecta el agente en voz/api.py según specs/05 y crea voz/pregenerar.py." |
