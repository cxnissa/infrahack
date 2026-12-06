# 07 · Caja negra
**Dueña:** Christel · **Bloque:** 4 (07:15) · **Dificultad:** baja. Casi todo ya existe, porque los eventos están guardados.

## Objetivo
Al terminar la emergencia, la operadora tiene la línea de tiempo completa (qué se dijo, qué entendió el agente, qué se decidió y quién lo decidió) para escribir el parte. Hoy eso sale de un cuaderno.

## Archivos
```
estado/parte.py          genera el parte en Markdown
web/caja-negra.html      vista de la línea de tiempo (puede reutilizar style.css)
```
Y en `server.py`:
- `GET /api/linea_de_tiempo` → `servicio.linea_de_tiempo()`: **todos** los eventos en orden cronológico (no solo los últimos 30).
- `GET /api/parte.md` → texto Markdown (`media_type="text/markdown"`).
- `GET /caja-negra` → sirve `web/caja-negra.html`.

## `estado/parte.py`
```python
def generar_parte(eventos: list[dict], estado: dict, lugares: dict) -> str
```
Estructura del Markdown:
```markdown
# Parte de emergencia · Incendio forestal Rodelillo
Generado por Canal 0 · 2026-12-06 · hora simulada 15:40–15:58

## Resumen
- Unidades: 151, 141, 61
- Pedidos: 2 (1 atendido, 1 pendiente: Carabineros) · tiempo de respuesta del agua: 12 min
- Alertas de silencio: 1 (151, 9 min)
- Mensajes no entendidos: 1 (c04) · corregidos por la operadora: 0
- Evacuación: Villa Alto Los Aromos · sugerida 15:51 · **aprobada por la operadora 15:52**

## Línea de tiempo
| Hora | Fuente | De → Para | Mensaje | Confianza |
|---|---|---|---|---|
| 15:41 | radio | 151 → Central | Ciento cincuenta y uno a Central. En el lugar… | 90% |
| 15:41 | agente | Central → 151 | Central a 151, conforme, pedido de agua recibido. | — |
| 15:52 | operadora | Central | Aprueba evacuación Villa Alto Los Aromos | — |

*Las transcripciones las generó una máquina y pueden tener errores. Las decisiones de evacuación las tomó una persona.*
```
Los números del resumen se calculan desde los eventos (no se escriben a mano).

## `web/caja-negra.html`
- Línea de tiempo vertical: hora a la izquierda y una tarjeta por evento.
- Color por fuente: radio (neutro), agente (azul), operadora (verde y destacada).
- Botón ▶ para escuchar el clip original cuando hay `audio_url`.
- Los eventos corregidos muestran "corregido por la operadora".
- Botón **"Descargar parte (.md)"**: es un link a `/api/parte.md` con atributo `download`.
- Link "← Volver a la consola" y, desde la consola, un link "Caja negra" en el encabezado.

## Criterios de aceptación
1. Después de correr el guion completo, `/caja-negra` muestra todos los eventos, incluidos los mensajes del agente y la decisión.
2. `/api/parte.md` se descarga y se lee bien en GitHub o en cualquier visor de Markdown.
3. Test: `generar_parte` con `eventos_ejemplo.json` contiene "aprobada por la operadora" y "1 atendido".

## Plan de tareas
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 4 (07:15) | `estado/parte.py` + test + rutas | "Lee specs/07. Implementa estado/parte.py, su test y las rutas en server.py." |
| 2 | 4 (08:00) | `web/caja-negra.html` | "Implementa web/caja-negra.html según specs/07, reutilizando web/style.css." |
| 3 | 4 (stretch) | Resumen escrito por el LLM al inicio del parte, con `voz.llm.completar(..., perfil="secundario")` (Velum) | Solo si sobra tiempo. |
