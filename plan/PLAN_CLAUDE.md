# Plan operativo para Claude (agentes que implementan)

## Reglas de trabajo
1. **Spec primero (Opus), código después (Sonnet).** Cada spec cabe en una pantalla: objetivo, entradas, salidas, criterios de aceptación, qué NO hacer.
2. Cada sesión de implementación toca **una sola spec** y **una sola carpeta**. A trabaja en `voz/`, B en `estado/` y `web/`. Lo compartido vive en `specs/00-contrato.md` y `data/`.
3. Nada de frameworks con build. Python 3.11 + FastAPI + SQLite + un solo `index.html` con Leaflet vanilla.
4. Todo proveedor (STT, LLM, TTS) detrás de una función `transcribir()`, `extraer_evento()`, `hablar()` con el endpoint en `.env`. Cambiar de proveedor = cambiar `.env`.
5. Cada spec trae un script de prueba (`python -m voz.probar clip01.wav`) que se pueda correr sin el resto del sistema.
6. Al terminar cada tarea: commit pequeño con mensaje en español.

## Estructura del repo (propuesta)
```
specs/   00-contrato.md 01-escucha.md 02-estado.md 03-mapa.md 04-alertas.md 05-voz.md 06-mcp.md 07-caja-negra.md
data/    lugares.json  vocabulario.json  guion.md
audio/   clips/*.wav  (ficticios, voces del equipo)
voz/     stt.py  llm.py  tts.py  radio_filtro.py  pipeline.py
estado/  motor.py  reglas.py  db.py
web/     index.html  app.js
server.py   (FastAPI: /clip, /ws, /aprobar, /estado)
mcp_server.py
.env.example
```

## Specs y orden
| # | Spec | Dueña | Bloque | Criterio de aceptación |
|---|---|---|---|---|
| 00 | Contrato (evento, estado, mensajes WS, lugares) | juntas/Opus | 01:00 | Ambas lo aprueban; JSON de ejemplo válido |
| 01 | Escucha: wav → texto → evento JSON | A | 1–2 | 8/10 clips dan `emisor` y `lugar_id` correctos |
| 02 | Motor de estado + SQLite | B | 1–2 | Aplicar los eventos del guion en orden da el estado esperado (test) |
| 03 | Mapa en vivo por WebSocket | B | 1–2 | Un POST de evento falso mueve el mapa < 1 s |
| 04 | Alertas: silencios, pedidos sin respuesta, evacuación | B | 3 | Con reloj simulado, B-3 pasa a rojo a los 8 min; evacuación nunca se envía sin aprobar |
| 05 | Voz: TTS + filtro radio + respuestas + "repita" | A | 3 | "¿grifo más cercano?" → audio con filtro suena en el navegador |
| 06 | MCP server (4 herramientas) | A | post-07 | Claude Desktop responde "¿qué pedidos siguen pendientes?" |
| 07 | Caja negra / línea de tiempo | B | post-07 | Exporta timeline legible del incidente |
| 08 | ~~Modo sin internet~~ | — | descartado | MacBook Neo con 8 GB |

## Decisiones (confirmadas 06-12 01:00)
- A = Cony, B = compañera (poca experiencia, sabe algo de Python: specs muy concretas, con tests y ejemplos).
- Lugar: cerro real de Valparaíso con calles y puntos inventados.
- Keys ya en mano: ElevenLabs, Mistral, Velum.

- STT: ElevenLabs Scribe; fallback Whisper (con `initial_prompt` de vocabulario).
- LLM: Mistral vía API compatible OpenAI; `LLM_BASE_URL` y `LLM_MODEL` en `.env` (Velum igual).
- Salida del LLM: JSON mode + validación con pydantic; si falla, `tipo: "otro"` y `confianza: 0`.
- Fuzzy match de unidades y calles con `rapidfuzz` contra `vocabulario.json`.
- Reloj del motor inyectable (para acelerar la demo de "sin reportar hace 8 min").
- Plan B de transcripción: `audio/clips/*.txt` junto a cada wav, declarado en el pitch.

## Puntos de control
- 04:30: clip → mapa funciona de punta a punta. Si no, solo se trabaja en eso.
- 06:15: guion de demo pasos 1–4 sin intervenir.
