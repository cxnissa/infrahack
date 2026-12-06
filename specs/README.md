# Specs · cómo trabajar con ellas

Cada spec es **una unidad de trabajo para una sesión de Claude Code con Sonnet**. Opus las escribió; Sonnet las implementa.

| # | Spec | Dueña | Bloque | Depende de |
|---|---|---|---|---|
| 00 | [Contrato](00-contrato.md) | juntas | arranque | — |
| 01 | [Escucha: audio → evento](01-escucha.md) | Cony | 1–2 | 00 |
| 02 | [Estado + servidor](02-estado.md) | Compañera | 1–2 | 00 |
| 03 | [Mapa en vivo](03-mapa.md) | Compañera (Cony pule) | 1–2 | 00, 02 |
| 04 | [Alertas y evacuación](04-alertas.md) | Compañera | 3 | 02 |
| 05 | [Voz del agente](05-voz-agente.md) | Cony | 3 | 01, 02 |
| 06 | [MCP server](06-mcp.md) | Cony | 4 | 02 |
| 07 | [Caja negra](07-caja-negra.md) | Compañera | 4 | 02 |

## Cómo abrir una sesión de implementación
```bash
cd BOMBEROS && git pull
claude --model sonnet
```
Y pegar como primer mensaje (cambiando el número):
```
Lee CLAUDE.md, specs/00-contrato.md y specs/02-estado.md.
Implementa SOLO la tarea 1 del plan de specs/02-estado.md.
No cambies archivos de otras carpetas ni el contrato.
Al terminar corre las pruebas del criterio de aceptación y dime qué pasó.
```
Una tarea por sesión, o varias seguidas si la sesión va bien. Si Sonnet se enreda dos veces con lo mismo, cambiar a Opus (`/model opus`) solo para destrabar.

## Reglas para no pisarse
- **Cony** toca `voz/`, `mcp_server.py`, `scripts/`, `audio/`, `data/guion.json`, `data/vocabulario.json`.
- **Compañera** toca `estado/`, `web/`, `server.py`, `bus.py`, `tests/`, `data/lugares.json`.
- Compartidos: `specs/00-contrato.md` y `requirements.txt`. Se avisa antes de cambiarlos.
- Commits chicos y seguidos: `git pull --rebase && git push` cada vez que algo funcione.
- Las keys van en `.env` y nunca se suben.

## Entorno (una vez por notebook)
```bash
uv venv --python 3.11
source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env   # pegar las keys
```
