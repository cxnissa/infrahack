# Canal 0 *(nombre tentativo)*

**Un agente que escucha la radio de bomberos, la convierte en un mapa vivo de la emergencia y habla por radio como un compañero más.**

> En la peor emergencia de Chile, las instituciones no podían escucharse. Construimos el agente que escucha por todos.

Hack Infra Futuro 2026 · Track 04 "Industrias Olvidadas".

## El problema
En Chile hay 314 Cuerpos de Bomberos y más de 57.000 voluntarios, y se coordinan por radio. En una emergencia grande el canal se satura y en la central una persona escucha todo y anota a mano. En el megaincendio de Valparaíso y Viña (feb. 2024), la comisión investigadora constató que las instituciones no podían escucharse entre sí y que las comunicaciones colapsaron.

La modernización en curso (P25, DMR) mejora el **canal**, pero no ayuda a **entender lo que se dice**. Canal 0 no reemplaza las radios: convierte lo que se dice por radio en datos.

## Qué hace
1. **Escucha:** clip de radio → transcripción → evento estructurado.
2. **Mapa vivo:** carros, focos, pedidos y personas en riesgo.
3. **Nota lo que falta:** unidades sin reportar y pedidos sin respuesta.
4. **Habla por radio:** responde preguntas y pide confirmaciones con voz filtrada de radio.
5. **Si no entiende, pregunta:** "B-3, repita ubicación".
6. **Sugiere evacuación:** siempre la aprueba una persona.
7. **MCP server:** cualquier agente puede consultar el estado de la emergencia.
8. **Caja negra:** la línea de tiempo completa del incidente.

## Arquitectura
```
clip .wav → STT (ElevenLabs Scribe) → LLM (Mistral / Velum) → evento JSON
  → motor de estado (SQLite) → WebSocket → mapa (Leaflet)
  → reglas (silencios, evacuación) → TTS + filtro de radio
  → MCP server (lee el mismo estado)
```

## Cómo correrlo
```bash
uv venv --python 3.11 && source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env   # completar las keys
python server.py       # abrir http://localhost:8000
pytest                 # pruebas del motor de estado y las reglas
```

## Estructura
```
specs/   especificaciones por módulo (00-contrato.md es el acuerdo común; ver specs/README.md)
data/    lugares, vocabulario y guion (ficticios)
audio/   clips de radio de la demo
voz/     STT, LLM, TTS y filtro de radio
estado/  motor de estado, reglas y base de datos
web/     mapa en vivo
plan/    plan de trabajo de la hackathon
```

## Qué es real y qué es simulado
- Los audios los grabó el equipo y son ficticios, con estática agregada. No usamos frecuencias reales ni datos de personas reales.
- Los lugares están inventados sobre un cerro real de Valparaíso.
- No se envían alertas SAE reales. La evacuación es solo un borrador que aprueba una persona.

## Equipo
Cony y equipo, con la ayuda de Claude Code.
