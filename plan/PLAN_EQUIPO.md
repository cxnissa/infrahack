# Plan de la noche · 01:00 → 07:00
*(versión para humanas — la versión para Claude está en PLAN_CLAUDE.md)*

**Meta de la noche:** a las 07:00 hay un clip de radio que entra y el mapa cambia solo, y el agente ya responde por radio a algo.
Si a las 04:30 el clip no mueve el mapa, **se corta todo lo demás** y solo se arregla eso.

**Roles**
- 🎙️ **A — Cony · Voz y agente:** audio, transcripción, LLM, TTS, radio, MCP. Lidera el pitch y pule la UI al final.
- 🗺️ **B — Christel · Mapa y estado:** backend, estado de la emergencia, mapa, alertas. Todo en Python con specs claras y tests: ideal para trabajar con Sonnet.
- Stack: Python + FastAPI + SQLite + un index.html con Leaflet. Las dos en Claude Code. Repo público creado por Cony.
- Lugar: un cerro real de Valparaíso, con calles y puntos inventados encima.
- Modo sin internet: **descartado** (el MacBook Neo tiene 8 GB). En su lugar, ElevenLabs a fondo para competir por el premio de mejor uso.
- **No se duerme:** después de las 07:00 hay un break largo para desayunar y luego se sigue con breaks cortos.

**Cómo usamos Claude (Pro)**
- **Opus = pensar.** Solo para specs, decisiones y destrabar bugs difíciles. Pro tiene límite por ventana de 5 h y Opus lo gasta rápido: úsenlo en ráfagas cortas.
- **Sonnet = construir.** Todo lo demás. Cada sesión de Sonnet parte con: *"lee CLAUDE.md y specs/0X-....md, implementa solo eso"*.
- Si una se queda sin cupo de Opus, la otra hace las preguntas de diseño.

---

## 01:00 – 01:30 · Arranque (las dos juntas)
- [ ] Responder las preguntas de Claude (10 min)
- [ ] Crear repo en GitHub, las dos con acceso, `.env.example`
- [ ] Opus escribe `specs/00-contrato.md` (formato del evento, del estado y de los mensajes al mapa). **Este archivo es el acuerdo entre las dos: nadie lo cambia sin avisar.**
- [ ] Opus escribe `data/lugares.json` (calles y puntos inventados con coordenadas) y `data/vocabulario.json` (unidades, claves radiales, calles)

## 01:30 – 02:45 · Bloque 1
| 🎙️ A | 🗺️ B |
|---|---|
| Escribir el guion de la emergencia (8–10 mensajes) | Backend mínimo que arranca (FastAPI + SQLite) |
| Grabar 2 clips y **probar transcripción YA** (es el riesgo #1) | Mapa Leaflet con los lugares fijos |
| Si sale bien, grabar el resto. Si sale mal: plan B (texto pre-transcrito) | Mapa que se actualiza con un JSON falso por WebSocket |

## ☕ 02:45 – 03:00 · Break (pararse, agua, comer algo)

## 03:00 – 04:30 · Bloque 2
| 🎙️ A | 🗺️ B |
|---|---|
| Clip → texto → LLM → JSON del evento | JSON del evento → estado (carros, focos, pedidos) |
| Corrección contra listas cerradas (unidades, calles) | Temporizador por unidad + pedidos sin respuesta |
| Botón/endpoint "procesar clip" | El estado se ve en el mapa en vivo |

## 🚩 04:30 · CHECKPOINT (juntas, 10 min)
- [ ] ¿Un clip entra y el mapa cambia solo? **Sí →** seguimos. **No →** las dos a arreglar eso.

## ☕ 04:40 – 04:55 · Break

## 04:55 – 06:15 · Bloque 3
| 🎙️ A | 🗺️ B |
|---|---|
| TTS (ElevenLabs) + filtro de radio (suena a walkie) | Alerta roja "151 sin reportar hace 8 min" |
| Respuesta a "¿grifo más cercano?" por radio | Sugerencia de evacuación con botón **Aprobar** |
| Si confianza baja → "151, repita ubicación" | Panel de pedidos pendientes |

## 06:15 – 06:45 · Prueba del guion de demo completo (juntas)
- [ ] Pasos 1–4 del guion de demo, de principio a fin, sin tocar código
- [ ] Anotar qué falló en la hoja de ruta

## 06:45 – 07:00 · Cierre
- [ ] Commit + push de todo
- [ ] Actualizar la hoja de ruta (qué quedó, qué falta)
- [ ] Break largo para desayunar (07:00–07:30)

---
**Después de las 07:00 (resumen):** MCP + Claude Desktop · caja negra · pulir UI · **pitch corto de mesa (~2 min con demo en vivo)** + pitch de la final · video de respaldo · **post en redes (obligatorio)** · ensayar 3 veces · entregar antes de **13:00**.

Resumen de los slides: ver `SLIDES_RESUMEN.md`. Importante: los jueces evalúan **en la mesa con demo en vivo**, así que la demo tiene que andar en el notebook.

## Revisiones de código (máximo 2 ultra reviews; quedan 3 gratis)
| Hora | Qué | Para qué |
|---|---|---|
| **06:00** | Commit de todo → `/code-review ultra` (1 de 2) | Revisar la integración voz ↔ estado (`voz/api.py`, `server.py`, `bus.py`): ahí aparecen los bugs que ningún test individual detecta. Corre en la nube mientras hacen la prueba de demo de las 06:15. Los arreglos van en el bloque 4. |
| **08:45** | Commit → `/code-review ultra` (2 de 2) | Antes del freeze de las 09:30: arreglar **solo** lo que pueda romper la demo en vivo. |
La tercera queda de reserva. La lanza Cony escribiendo el comando (Claude no puede lanzarla solo).
