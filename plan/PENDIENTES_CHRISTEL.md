# Pendientes para Christel (salen de la code review ultra del 6-dic, ~05:30)

Antes de tocar nada: `git pull --rebase --autostash`. Cony ya cambió `web/app.js` (cola de audio, salto de 9 min), `voz/api.py`, `estado/reloj.py` (contador `generacion`) y `data/guion.json`.

## Para la demo (hacer primero)
1. **Panel de Atención duplica los pedidos en rojo** (`renderAtencion`, `web/app.js` ~líneas 285-296).
   `estado/reglas.py` ya agrega una alerta roja `pedido_sin_respuesta` por cada pedido atrasado, y `renderAtencion` además lista cada pedido pendiente. Resultado: "PEDIDO DE AGUA DE 151 SIN RESPUESTA HACE 9 MIN" y "PEDIDO DE AGUA · 151 · 9 MIN SIN RESPUESTA", dos líneas rojas por el mismo pedido.
   Arreglo: al listar `est.pedidos`, saltar los que tengan `p.alerta === "roja"` (ya salen como alerta), o saltar las alertas de tipo `pedido_sin_respuesta`.

## Opcionales (si queda tiempo, no bloquean la demo)
2. **`estado/servicio.py` · `decidir_sugerencia`** no comprueba que la sugerencia exista ni que siga `pendiente`. Un id mal escrito, o aprobar dos veces, igual guarda un evento `decision` y repite el anuncio por radio. La interfaz solo manda ids reales, así que casi no se ve. Arreglo: si `reglas` está cargado, rechazar (404/422) si `sug_id` no está entre las sugerencias `pendiente` del estado actual, antes de `registrar_evento`.
3. **`bus.broadcast`** envía a cada navegador en secuencia y sin tiempo límite. Un navegador que se duerme sin cerrar el socket puede frenar el loop de 1 s (reloj congelado, el agente llama tarde). Arreglo: `asyncio.wait_for(ws.send_json(...), 2)` y sacar al cliente que falle.
4. **`/api/evento` y `corregir_evento`** guardan cualquier JSON. Un evento mal formado (por ejemplo `"pedido": "agua"` en vez de un objeto) hace fallar `construir_estado` en cada recálculo hasta un `/api/reset`. Solo afecta al plan B manual. Arreglo: normalizar o validar al guardar.
5. **Descartar una evacuación es para siempre** (`estado/reglas.py`, `_evacuacion`): la decisión se guarda por id de zona. Si la operadora descarta con el fuego lejos, no vuelve a aparecer aunque el fuego llegue. Caso raro en una demo de 10 min; mencionar si preguntan.
6. **La lista de eventos se corta en 30** (`MAX_EVENTOS`) y la regla de "no se entendió" solo mira esa ventana. En una demo corta no pasa.

## Ya está resuelto (no repetir)
- Texto del mensaje sin aparecer antes del audio, `R` corta el audio que suena, barra de audio.
- Reinicio con `R` ya no deja tareas escribiendo en la emergencia nueva.
- `clip_id` validado en `/api/clip`.
- MCP: la línea de tiempo muestra lo dicho por Central.

## Decisión tomada
Con el salto de 9 min, la **151 y la 141** quedan en rojo y el agente llama a las dos. Es a propósito (ver `data/guion.json`, paso 4).
