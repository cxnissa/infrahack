# Plan operativo para Claude (agentes que implementan)

## Reglas de trabajo
1. **Spec primero (Opus), código después (Sonnet).** Cada spec cabe en una pantalla: objetivo, entradas, salidas, criterios de aceptación, qué NO hacer.
2. Cada sesión de implementación toca **una sola spec** y **una sola carpeta**. A trabaja en `voz/`, B en `estado/` y `web/`. Lo compartido vive en `specs/00-contrato.md` y `data/`.
3. Nada de frameworks con build. Python 3.11 + FastAPI + SQLite + un solo `index.html` con Leaflet vanilla.
4. Todo proveedor (STT, LLM, TTS) detrás de una función `transcribir()`, `extraer_evento()`, `hablar()` con el endpoint en `.env`. Cambiar de proveedor = cambiar `.env`.
5. Cada spec trae un script de prueba (`python -m voz.probar clip01.wav`) que se pueda correr sin el resto del sistema.
6. Al terminar cada tarea: commit pequeño con mensaje en español.

## Specs
Todo el detalle (estructura, interfaces, tareas, prompts para Sonnet y criterios de aceptación) está en `specs/`. Índice y forma de trabajo: `specs/README.md`.

Decisiones de diseño clave:
- **El estado se calcula, no se guarda**: `construir_estado(eventos, ahora)` es una función pura → fácil de probar, la caja negra sale gratis y corregir es trivial.
- **Reloj simulado** con salto (tecla S) para demostrar los silencios en segundos.
- **El agente habla con plantillas deterministas** (no con el LLM) → rápido y predecible en vivo; TTS con caché y pre-generación.
- **Bus interno** (`bus.py`) para que la voz reaccione a alertas y decisiones sin acoplarse al estado.
- **MCP solo de lectura**: un agente consulta, pero no puede evacuar.
- La demo avanza con **Espacio** (clip siguiente del guion), **S** (+6 min) y **R** (reiniciar).

## Decisiones (confirmadas 06-12 01:00)
- A = Cony, B = compañera (poca experiencia, sabe algo de Python: specs muy concretas, con tests y ejemplos).
- Lugar: cerro real de Valparaíso con calles y puntos inventados.
- Keys ya en mano: ElevenLabs, Mistral, Velum. LLM principal: mistral-small.
- Escenario: incendio forestal que baja hacia casas en Rodelillo; 3 unidades (B-3, B-5, F-1) + Central.
- Demo en la mesa: clips pregrabados que avanzan con la barra espaciadora, sin micrófono en vivo. Corre en el notebook de Cony.
- El agente llama solo a las unidades en silencio; la evacuación siempre con clic.
- Entorno: Python 3.11 con uv (el sistema tiene 3.9). Sin ffmpeg: usar afconvert.

- STT: ElevenLabs Scribe; fallback Whisper (con `initial_prompt` de vocabulario).
- LLM: Mistral vía API compatible OpenAI; `LLM_BASE_URL` y `LLM_MODEL` en `.env` (Velum igual).
- Salida del LLM: JSON mode + validación con pydantic; si falla, `tipo: "otro"` y `confianza: 0`.
- Fuzzy match de unidades y calles con `rapidfuzz` contra `vocabulario.json`.
- Reloj del motor inyectable (para acelerar la demo de "sin reportar hace 8 min").
- Plan B de transcripción: `audio/clips/*.txt` junto a cada wav, declarado en el pitch.

## Puntos de control
- 04:30: clip → mapa funciona de punta a punta. Si no, solo se trabaja en eso.
- 06:15: guion de demo pasos 1–4 sin intervenir.
