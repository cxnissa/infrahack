# CLAUDE.md — Hack Infra Futuro 2026 · Track 04 "Industrias Olvidadas"

## Contexto
- Hackathon de 24 h (UDD Santiago, 5–6 dic 2026). Equipo de 2 personas.
- **Entrega: domingo 13:00.** Evaluación 13:45–18:00. Hay que publicar evidencia en una red social.
- Rúbrica: Impacto 35% · Creatividad 25% · Funcionalidad 25% · Complejidad técnica 15%.
- Tema del evento: "infraestructura que un agente pueda usar de verdad".
- Track: "Los sectores que mueven el país todavía operan como en 1998. Software o agentes de IA para cambiarle la vida a quien hace el trabajo duro." Bullets clave: *voz, radio o WhatsApp*; *agentes que resuelven despachos*; *anticipan accidentes*.
- Perks: ElevenLabs (STT Scribe + TTS), Velum Labs (modelos open source ilimitados 24 h), Mistral ($40).

## La idea (nombre tentativo: "Canal 0")
**Un agente que escucha la radio de bomberos, la convierte en un mapa vivo de la emergencia y habla por la radio como un compañero más.**

Frase de pitch: "En la peor emergencia de Chile, las instituciones no podían escucharse. Construimos el agente que escucha por todos."

### Problema (con fuentes)
- 314 Cuerpos de Bomberos, +57.000 voluntarios. Coordinación por radio; el canal se satura y una persona escucha y anota a mano.
- Megaincendio Valparaíso/Viña, feb 2024 (~135–137 muertos según fuente):
  - Senapred emitió alertas SAE "haciendo una especie de mapeo de una interpretación" de la radio de bomberos (Cooperativa, 29-05-2024).
  - Bomberos declaró ante la comisión investigadora que no hay frecuencias de coordinación regional y no podía hablar con Carabineros (Mercurio de Valparaíso, 17-05-2024).
  - Conaf reconoció colapso total de comunicaciones entre 17:00 y 19:00 (Emol, 18-04-2024); Contraloría confirmó "intermitencias críticas" en radio VHF/satelital (El Desconcierto, 21-01-2025).
- La modernización en curso (P25, DMR, SIDEM, plataforma estatal a 3 años) mejora el *canal*, no *entender lo que se dice*. Posicionamiento: "No reemplazamos las radios. Convertimos lo que se dice por radio en datos."

### Persona
La operadora de la central de alarmas de un Cuerpo de regiones: escucha todo a la vez y anota en un cuaderno.

## Funcionalidades (por prioridad)
1. **Escucha** (núcleo): clip de audio → transcripción → LLM extrae JSON → estado de la emergencia.
2. **Mapa vivo** (núcleo): carros, foco(s) de fuego, pedidos, personas en riesgo. Lugares inventados con coordenadas fijas (sin geocodificar).
3. **Nota lo que falta** (núcleo): temporizador por unidad → "151 sin reportar hace 8 min"; pedidos sin respuesta → alerta roja.
4. **Habla por radio**: TTS (ElevenLabs) + filtro de radio (pasa banda 300–3000 Hz + estática). Responde preguntas ("Central, ¿grifo más cercano?") y pide confirmaciones ("151, confirmen posición").
5. **Si no entiende, pregunta**: confianza baja → "151, repita ubicación". La operadora ve audio + texto y corrige con un clic.
6. **Sugiere evacuación**: fuego a < X m de zona poblada → borrador de alerta → **una persona aprueba**. Nunca automático.
7. **MCP server**: `estado_emergencia`, `pedidos_pendientes`, `unidades_sin_reporte`, `linea_de_tiempo`. Demo: consultarlo desde Claude Desktop.
8. **Caja negra**: línea de tiempo completa al final (insumo para el parte).
9. **Modo sin internet** (stretch): faster-whisper / whisper.cpp + LLM local (Ollama) + mapas cacheados + TTS local (Piper). Demo: apagar el wifi en vivo.

Fuera de alcance: hardware de radio real, escuchar frecuencias reales, alertas SAE reales, llamar al 133/132.

## Arquitectura
```
[clips .wav con estática] → STT (ElevenLabs Scribe o Whisper, con vocabulario)
   → LLM (Mistral/Velum, endpoint configurable en .env) → JSON de eventos
   → motor de estado (unidades, pedidos, focos, timers) → SQLite
   → WebSocket → dashboard (Leaflet + OSM)
   → reglas (silencios, evacuación) → TTS + filtro radio → reproducir en el navegador
   → MCP server (lee el mismo estado)
```

### Esquema de evento (salida del LLM)
```json
{
  "t": "2026-12-06T03:12:40",
  "emisor": "151",
  "receptor": "Central",
  "tipo": "llegada | ubicacion | pedido | alerta_personas | avance_fuego | confirmacion | pregunta | otro",
  "lugar": "Los Aromos con Pasaje 5",
  "lugar_id": "aromos_p5",
  "detalle": "fuego avanzando hacia pasaje 5, piden apoyo de agua",
  "pedido": {"recurso": "agua", "estado": "pendiente"},
  "confianza": 0.82,
  "texto_original": "..."
}
```

### Transcripción (riesgo principal)
- Grabar los audios con voz clara y acento chileno real; agregar la estática después.
- Pasar vocabulario al STT (prompt inicial de Whisper; verificar si Scribe acepta key terms): claves, unidades, calles del sector.
- El LLM corrige contra listas cerradas (unidades y calles conocidas) con fuzzy match: elige entre opciones, no adivina.
- Procesar clip por clip, no streaming.
- **Probar en la primera hora.** Plan B: texto pre-transcrito, declarado honestamente.
- Buscar las claves radiales reales de Bomberos de Chile para el diccionario.

## Plan de horas
| Hora | Persona A (voz y agente) | Persona B (mapa y estado) |
|---|---|---|
| 00:45–02:30 | Guion de la emergencia + grabar 8–10 clips | Mapa, lugares fijos, modelo de datos |
| 02:30–05:00 | STT + LLM → JSON | JSON → estado → mapa en vivo (WebSocket) |
| **05:00** | **Checkpoint: un clip entra y el mapa cambia solo. Si no, recortar todo lo demás.** | |
| 05:00–08:00 | TTS + filtro radio, respuestas y "repita" | Silencios + sugerencia de evacuación |
| 08:00–10:00 | MCP + prueba desde Claude Desktop | Caja negra + pulir UI |
| 10:00–12:00 | Pitch + ensayar demo 3 veces | Video de respaldo + publicación en redes |
| 12:00–13:00 | Colchón | |
Dormir por turnos ~1 h cerca de las 06:00.

## Progreso
### Persona A (Cony) · voz y agente
**Bloque 1 completo** (spec 01, tareas 1–5b):
- ✅ Clips grabados (6 del guion, 2 tomas c/u) → `audio/clips/c01..c06.wav` con efecto radio (c04 con estática fuerte). Tomas elegidas con `python scripts/preparar_clips.py c01=c01final-2 ...`. Los `x01–x03` son guiones extra, no están en `guion.json`.
- ✅ STT: ElevenLabs Scribe v2 con `keyterms` (lista de strings, un campo multipart repetido; ≤50 caracteres y ≤5 palabras c/u). Sin keyterms Scribe escribe "Baromos" por "Aromos".
- ✅ LLM: `voz/llm.py` con perfil principal (Mistral) y secundario (Velum); respaldo automático al secundario si el principal falla o tarda > 6 s. Velum razona antes de responder: latencia de 1 a 30 s.
- ✅ `voz/normalizar.py` (fuzzy con `token_sort_ratio`; `WRatio` daba falsos positivos) y `voz/pipeline.py` (nunca lanza excepciones).
- ✅ `python -m voz.probar <wav>` y `python -m voz.evaluar [--comparar]`. Resultado con voces reales: Mistral 6/6 emisor+lugar, 5/6 tipo, 1.2 s; Velum 5/6 y 6/6, 2.0 s; c04 con confianza 0.10. **Mistral queda de principal.**
- ✅ `PLAN_B_TEXTO=1` probado (c01 sin llamar a Scribe, LLM real).
- ✅ c05 regrabado más corto (toma `c05nuevo-1`, 0,95 de confianza, personas y carabineros detectados). `texto_esperado` actualizado en `guion.json`. Salto de tiempo de la demo: 9 min.

**Bloque 3 (spec 05), tarea 6 de spec 01 y Bloque 4 (spec 06): hechos y probados de punta a punta** (6-dic, ~06:00):
- ✅ `voz/tts.py`: ElevenLabs `pcm_16000` + filtro radio + pitido final. Caché por `sha1(voz|modelo|texto)[:10].wav` en `audio/out/` (si cambia la voz se regenera). Voz elegida en `.env`. Correr `python -m voz.pregenerar` antes de presentar y tras cambiar voz/modelo.
- ✅ `voz/agente.py`: repita, grifo, acuse, silencio (a todas las unidades en rojo: 151 y 141), anuncio de evacuación. Solo `fuente: "radio"` dispara respuestas; un mensaje del agente no dispara otro.
- ✅ `voz/api.py`: `/api/clip`, `/api/texto`, `/api/demo/siguiente|reiniciar`. `clip_id` validado. Contador `reloj.generacion`: tras `R` las tareas en segundo plano ya no escriben en la emergencia nueva.
- ✅ `mcp_server.py` (spec 06): 5 herramientas solo lectura vía HTTP (`estado_emergencia`, `pedidos_pendientes`, `unidades_sin_reporte`, `linea_de_tiempo`, `sugerencias_pendientes`), texto en español con HH:MM. Probado en Claude Desktop (config con `.venv/bin/python`; reiniciar con ⌘Q tras cambios). Para respuestas cortas, pedir "en tres líneas".
- ✅ Checkpoint punta a punta: clip → estado → mapa → agente por radio → aprobar evacuación → anuncio. Probado en el navegador.
- ✅ c05 regrabado más corto (toma `c05nuevo-1`). `PLAN_B_TEXTO=1` probado.
- ✅ Demo: el salto de tiempo (tecla S y paso 4 del guion) es de **9 min**: 151 y 141 quedan en rojo y el agente llama a las dos. Decisión a propósito.
- ✅ Code review ultra #2 hecha (PR #1, ya cerrado). Lo pendiente para Christel está en `plan/PENDIENTES_CHRISTEL.md`.
- ⏳ Falta: video de respaldo del MCP (esperar la caja negra de Christel, spec 07), ensayar la demo 3 veces, pitch corto de mesa (~2 min con demo en vivo) + pitch de la final, 2-3 slides (problema Valparaíso / qué hicimos y cómo funciona / límites y decisión humana), post en redes (obligatorio), entregar antes del domingo 13:00.
- ⚠️ Antes de decir cifras o citas en el pitch, verificar con fuente (ver `plan/HECHOS_PITCH.md` cuando exista). "Red de radio por compañía" no está verificado: las centrales de alarmas son por Cuerpo.

Tests: `pytest tests` (sin red).

### Persona B (Christel) · mapa y estado
- Spec 02 tarea 1: `bus.py`, `estado/config.py`, `estado/reloj.py`, `server.py` mínimo.
- Spec 03 tareas 1–5: mapa, paneles, corrección de eventos y tarjeta de evacuación (`web/index.html`, `web/app.js`).
- Spec 02 tareas 3–5: `geo.py`, `motor.py`, `db.py`, `servicio.py`, rutas de B en `server.py`, loop de 1 s y `cargar_ejemplo`.
- Spec 04: reglas de silencio, pedido sin respuesta, mensaje no entendido y sugerencia de evacuación (`estado/reglas.py`).
- ✅ Spec 07, tarea 1 (caja negra): `estado/parte.py` (`generar_parte`) con test, y rutas `GET /api/linea_de_tiempo`, `GET /api/parte.md` (descarga) y `GET /caja-negra`.
- ✅ Barra de audio en la consola: mientras suena un audio muestra quién habla y el texto; al terminar, el mensaje queda en RADIO.
- ✅ Pendientes de la revisión ultra (`plan/PENDIENTES_CHRISTEL.md`), todos resueltos:
  pedidos en rojo ya no se duplican en Atención; aprobar/descartar valida la sugerencia (404 si no existe, 409 si ya se decidió);
  `bus.broadcast` en paralelo con límite de 2 s; los eventos se normalizan al guardar; una evacuación descartada reaparece si el fuego se acerca 100 m o más
  (`EVAC_REAPARECE_M`; la decisión guarda `distancia_m`); la regla de "no se entendió" mira todos los eventos, no solo los últimos 30.
- ✅ Spec 07, tarea 2: `web/caja-negra.html` (línea de tiempo con colores por fuente, ▶ de audio, "corregido por la operadora", descarga del parte y links de ida y vuelta con la consola). Los estilos compartidos están en `web/style.css`.
- ⏭️ Siguiente (la parte de Christel está completa): prueba de punta a punta con Cony, ensayar la demo 3 veces, video de respaldo y publicación en redes. Tests: `pytest tests` (126 pasan).

## Guion de demo
1. Radio con estática: "Ciento cincuenta y uno a Central. En el lugar, fuego avanzando hacia pasaje 5, solicito apoyo de agua." → aparecen el carro, el foco y el pedido.
2. "Central, ¿grifo más cercano?" → el agente responde **por radio**.
3. Pasan 9 minutos → rojo: "151 sin reportar hace 9 min" y lo mismo la 141 → el agente llama a las dos por radio.
4. El fuego avanza hacia zona poblada → "¿Enviar alerta de evacuación?" → la operadora aprueba.
5. Desde Claude Desktop: "¿qué pedidos siguen pendientes?" vía MCP.
6. (Stretch) apagar el wifi y seguir funcionando.

## Respuestas para el jurado
- **¿Ya se moderniza?** Se moderniza el canal (P25/DMR), no la comprensión. Más radios conectadas = más audio que entender.
- **¿Y si se cae internet?** La radio no usa internet; el agente vive junto a la radio, con modelos open source locales.
- **¿Acento chileno / ruido?** Vocabulario + corrección contra listas cerradas + pregunta "repita" + la operadora corrige.
- **¿Reemplaza personas?** No: la operadora decide; el agente escucha, ordena y avisa. La evacuación siempre la aprueba una persona.
- **No prometer** que habría evitado muertes: ataca un problema que identificó la comisión investigadora.

## Reglas para el código
- Simple y funcional antes que bonito. Nada de sobre-ingeniería.
- Endpoints y keys en `.env` (STT, LLM, TTS intercambiables).
- Datos ficticios; nada de audios ni datos reales de personas.
