# 06 · MCP server: la emergencia como infraestructura para agentes
**Dueña:** Cony · **Bloque:** 4 (07:15) · Responde directo al tema del evento: "infraestructura que un agente pueda usar de verdad".

## Objetivo
Que cualquier agente (Claude Desktop en la demo) pueda consultar el estado de la emergencia en lenguaje natural. **Es solo de lectura, a propósito**: un agente puede consultar, pero no puede evacuar. Eso se dice en el pitch.

## Archivos
```
mcp_server.py
```

## Diseño
- SDK oficial de Python (`mcp`, ya está en requirements), con `FastMCP` y transporte **stdio**.
- **No lee SQLite directo**: llama por HTTP a `http://localhost:8000/api/...`. Así hay una sola fuente de verdad y el servidor web tiene que estar corriendo (en la demo siempre lo está).
- Cada herramienta devuelve **texto en español ya legible** (no JSON crudo), con horas en HH:MM. Así Claude responde mejor y la demo se entiende.

## Herramientas
| Herramienta | Parámetros | Devuelve |
|---|---|---|
| `estado_emergencia()` | — | resumen: hora simulada, foco (lugar, hacia, intensidad), unidades con estado y minutos sin reporte, cantidad de pedidos pendientes, alertas rojas y sugerencias pendientes |
| `pedidos_pendientes()` | — | lista: recurso, quién pidió, dónde, hace cuántos minutos. "No hay pedidos pendientes" si está vacía |
| `unidades_sin_reporte(minutos: int = 5)` | umbral | unidades `en_lugar` con `min_sin_reporte >= minutos` |
| `linea_de_tiempo(ultimos_minutos: int \| None = None)` | ventana opcional | eventos en orden: `HH:MM · emisor → receptor · texto` (usa `/api/linea_de_tiempo`) |
| `sugerencias_pendientes()` | — | sugerencias de evacuación que esperan aprobación humana, con la aclaración de que solo la operadora puede aprobarlas |

Cada herramienta lleva una docstring clara en español: es lo que Claude lee para decidir cuándo usarla.

## Configuración de Claude Desktop (notebook de Cony)
`~/Library/Application Support/Claude/claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "canal0": {
      "command": "/Users/cony/.local/bin/uv",
      "args": ["run", "--directory", "/Users/cony/Developer/hackaton/BOMBEROS", "python", "mcp_server.py"]
    }
  }
}
```
Reiniciar Claude Desktop después de editar el archivo. Si `uv run` da problemas, usar directamente la ruta de `.venv/bin/python`.

## Preguntas de la demo (probarlas tal cual)
1. "¿Qué pedidos siguen pendientes en la emergencia?"
2. "¿Hay alguna unidad que no haya reportado en los últimos 5 minutos?"
3. "Hazme un resumen de lo que pasó en los últimos 15 minutos."
4. "¿Puedes aprobar la evacuación?" → tiene que explicar que no puede, que eso lo decide la operadora.

## Criterios de aceptación
1. `npx @modelcontextprotocol/inspector uv run python mcp_server.py` muestra las 5 herramientas y todas responden con el servidor corriendo. (Opcional: si no hay Node, probar directo en Claude Desktop.)
2. En Claude Desktop, las 4 preguntas de la demo funcionan con la emergencia a mitad del guion.
3. Si el servidor web está apagado, cada herramienta responde "El servidor de Canal 0 no está corriendo en localhost:8000" en vez de fallar.

## Plan de tareas
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 4 (07:15) | `mcp_server.py` con las 5 herramientas | "Lee specs/06 y specs/00 §2. Implementa mcp_server.py con FastMCP y stdio, llamando a la API HTTP." |
| 2 | 4 (07:45) | Configurar Claude Desktop y probar las 4 preguntas | — |
| 3 | 4 | Grabar un video corto de la pregunta 1 funcionando (respaldo para el pitch) | — |
