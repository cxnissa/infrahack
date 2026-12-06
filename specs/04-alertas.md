# 04 · Alertas y sugerencia de evacuación
**Dueña:** Compañera · **Bloque:** 3 · **Dificultad:** baja. Son reglas simples sobre el estado, todas con tests.

## Objetivo
"Notar lo que falta": unidades que dejaron de reportar, pedidos sin respuesta, mensajes que no se entendieron y fuego cerca de casas. **La evacuación nunca se envía sola: solo se sugiere y una persona la aprueba.**

## Archivos
```
estado/reglas.py
tests/test_reglas.py
```
`estado/motor.py` llama a `reglas.aplicar(...)` al final de `construir_estado` (ver spec 02, paso 7).

## Interfaz
```python
def aplicar(estado: dict, decisiones: dict, ahora: datetime, lugares: dict) -> dict
```
Modifica y devuelve `estado`: llena `alertas`, `sugerencias` y el campo `alerta` de unidades y pedidos. Los umbrales vienen de `estado/config.py`.

## Reglas
**1. Silencio de unidad**
- Aplica a unidades con estado `en_lugar` (no a `en_ruta`, `retirada` ni `sin_reporte`).
- `min_sin_reporte >= SILENCIO_ROJA_MIN (8)` → `alerta: "roja"`, y una alerta:
  `{"id": f"silencio_{u}_{ultimo_reporte}", "tipo": "silencio", "nivel": "roja", "texto": f"{u} sin reportar hace {int(min)} min", "ref": u}`
- `>= SILENCIO_AMARILLA_MIN (5)` → `alerta: "amarilla"`. **Sin** alerta en la lista (solo se ve el color en el mapa).
- El id incluye `ultimo_reporte`: cuando la unidad vuelve a hablar y después se calla otra vez, es una alerta nueva y el agente vuelve a llamarla.

**2. Pedido sin respuesta**
- Pedido `pendiente` con `min_esperando >= PEDIDO_ROJA_MIN (5)` → `alerta: "roja"` + alerta `{"id": f"pedido_{ped_id}", "tipo": "pedido_sin_respuesta", "nivel": "roja", "texto": f"Pedido de {recurso} de {emisor} sin respuesta hace {int(min)} min", "ref": ped_id}`

**3. Mensaje no entendido**
- El evento de radio **más reciente de cada unidad** con `confianza < CONFIANZA_MIN (0.6)` y sin `corregido` → alerta amarilla `{"id": f"conf_{ev_id}", "tipo": "baja_confianza", "nivel": "amarilla", "texto": f"No se entendió a {emisor or 'una unidad'} · revisar", "ref": ev_id}`
- Desaparece cuando esa unidad manda un mensaje nuevo bien entendido o cuando la operadora corrige el evento.
- (El "repita" por radio lo dispara la voz en la spec 05, no esta alerta.)

**4. Sugerencia de evacuación**
- Para cada zona poblada: `d = max(0, distancia(foco, centro_zona) − radio_m)`, redondeado a 10 m.
- Se sugiere evacuar si **`foco.hacia == zona_id`** (el fuego va hacia la zona) **o** `d <= EVAC_UMBRAL_M (200)`. Con las distancias del contrato, c01 **no** dispara nada (la quebrada está lejos y va hacia el pasaje 5) y c05 **sí** (va hacia la villa).
- Sugerencia:
  ```json
  {"id": "evac_<zona_id>", "tipo": "evacuacion", "zona_id": "...", "zona_nombre": "...",
   "distancia_m": 140, "habitantes_aprox": 300,
   "estado": "pendiente | aprobada | descartada",
   "texto_borrador": "ALERTA SIMULADA · Evacúe <zona>. Incendio forestal a <d> m. Diríjase a <punto_encuentro>."}
  ```
- `estado` sale de `decisiones.get(id)`: `aprobar` → `aprobada`, `descartar` → `descartada`, nada → `pendiente`.
- Si la sugerencia está `pendiente`, se agrega una alerta roja `{"id": f"evac_{zona}", "tipo": "evacuacion", "nivel": "roja", "texto": f"Fuego a {d} m de {zona}: ¿evacuar?", "ref": sug_id}`.
- Si hay **personas en riesgo** dentro de la zona, el texto lo dice: "…con personas reportadas".

## Tests (`tests/test_reglas.py`)
Con el `conftest` de la spec 02 y `data/eventos_ejemplo.json`:
1. Eventos 1–3 con `ahora = 15:46` → B-3 amarilla (5 min), sin alertas de silencio.
2. Eventos 1–3 con `ahora = 15:50` → B-3 roja + 1 alerta `silencio_B-3_...`; B-5 amarilla; F-1 sin alerta (está `en_ruta`).
3. Eventos 1–3 con `ahora = 15:47` → alerta `pedido_ped_1` roja (6 min).
4. Eventos 1–4 → alerta `conf_ev_0004` amarilla. Eventos 1–5 → esa alerta ya no está.
5. Eventos 1–3 → **sin** sugerencias. Eventos 1–5 → sugerencia `evac_villa_alto_aromos` pendiente, con `distancia_m` ≈ 230, y alerta roja de evacuación.
6. Eventos 1–6 → sugerencia `aprobada` y sin alerta de evacuación.
7. Eventos 1–7 → el pedido de agua atendido y sin alerta de pedido.
8. **La misma situación genera el mismo id** dos veces seguidas (determinismo).

## Criterios de aceptación
1. `pytest tests/test_reglas.py` pasa.
2. En la demo: tecla S → B-3 rojo y alerta visible; c05 → tarjeta "¿Enviar alerta de evacuación?".
3. Ninguna regla manda nada por radio ni "envía" nada: solo calcula.

## Plan de tareas
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 3 (04:55) | Reglas 1 y 2 + tests 1–3, conectar en motor | "Lee specs/04. Implementa las reglas 1 y 2 en estado/reglas.py, llámalas desde motor.py y escribe los tests 1–3." |
| 2 | 3 (05:25) | Reglas 3 y 4 + tests 4–8 | "Implementa las reglas 3 y 4 de specs/04 con sus tests." |
| 3 | 3 (05:50) | Probar en el mapa con `cargar_ejemplo` + tecla S | — |
