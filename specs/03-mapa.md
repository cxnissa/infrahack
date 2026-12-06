# 03 · Mapa en vivo
**Dueña:** Christel (Cony pule el diseño en el bloque 4) · **Bloques:** 1 y 2

## Objetivo
Una sola página que la operadora mira durante toda la emergencia. Muestra el mapa con todo lo que pasa, la radio transcrita y lo que requiere su atención. Es también **la pantalla de la demo**: tiene que entenderse en 5 segundos desde un metro de distancia.

## Archivos
```
web/index.html      estructura + Leaflet 1.9.4 desde unpkg
web/app.js          WebSocket, render del mapa y de los paneles, teclas de la demo
web/style.css
```
Sin npm, sin build y sin frameworks. JavaScript plano.

## Layout (pantalla de notebook, 1440×900)
```
┌───────────────────────────────────────────────────────────────┬──────────────────────┐
│ CANAL 0 · Incendio forestal Rodelillo    15:52  ● EN VIVO      │  ATENCIÓN (rojo)     │
├───────────────────────────────────────────────────────────────┤  · 151 sin reportar  │
│                                                               │    hace 9 min        │
│                     MAPA (Leaflet + OSM)                      │  · Pedido de agua    │
│   ● 151   ● 141   ● 61   🔥 foco → flecha hacia la villa      │    sin respuesta     │
│   ◯ Villa Alto Los Aromos (círculo, rojo si está en riesgo)   │  ┌────────────────┐  │
│   💧 grifos   ⚠ personas en riesgo                             │  │ ¿EVACUAR VILLA?│  │
│                                                               │  │ [Aprobar] [No] │  │
│                                                               │  └────────────────┘  │
│                                                               ├──────────────────────┤
│                                                               │  RADIO (más nuevo    │
│                                                               │  arriba)             │
│                                                               │  15:51 151 ▶ 86%     │
│                                                               │  "nos replegamos…"   │
│                                                               │  15:50 CENTRAL 🤖    │
│                                                               │  "151, repita…"      │
└───────────────────────────────────────────────────────────────┴──────────────────────┘
  [Espacio] siguiente clip   [S] +6 min   [R] reiniciar   (barra chica, abajo)
```

## Comportamiento
**Conexión**
- Al cargar: `fetch("/api/estado")` y render. Luego abrir `ws://<host>/ws`. Si se cae, reconectar cada 2 s y mostrar "Reconectando…" en el encabezado.

**Mapa**
- Centro y zoom desde `data/lugares.json` (servir `/data/lugares.json` como estático o con una ruta).
- Capas fijas (se dibujan una vez): zonas pobladas (círculo con `radio_m`, gris), grifos (punto azul chico con tooltip).
- Capas dinámicas (se redibujan con cada `estado`; lo más simple es `layerGroup.clearLayers()` y volver a dibujar):
  - **Unidades**: `circleMarker` con etiqueta permanente (`151`). Color según `alerta`: null → azul oscuro, `amarilla` → ámbar, `roja` → rojo parpadeante (clase CSS con animación). `en_ruta` → borde punteado.
  - **Foco**: círculo rojo/naranja con radio según intensidad (bajo 40 m, medio 70 m, alto 110 m) y animación de pulso. Si tiene `hacia`, una línea discontinua con flecha hasta `hacia_lat`/`hacia_lon`.
  - **Personas en riesgo**: ícono ⚠ (divIcon) con tooltip del detalle.
  - **Zona en riesgo**: si hay una sugerencia de evacuación para una zona, el círculo de esa zona se pone rojo transparente.
- Al llegar algo nuevo (unidad que aparece, foco que se mueve), `map.flyTo` suave **solo si queda fuera de la vista**.

**Panel ATENCIÓN** (arriba a la derecha, siempre visible)
- Lista de `estado.alertas`, primero las rojas. Si no hay alertas: "Sin pendientes" en gris.
- **Tarjeta de sugerencia** por cada `sugerencias` con `estado: "pendiente"`: título "¿Enviar alerta de evacuación?", el `texto_borrador`, la distancia, y los botones **Aprobar** y **Descartar** (`POST /api/sugerencias/{id}/aprobar|descartar`). Al aprobar, la tarjeta cambia a verde: "Alerta enviada (SIMULADA) · aprobada por la operadora 15:52".
- Pedidos pendientes, con los minutos esperando.

**Panel RADIO** (abajo a la derecha, con scroll)
- Un ítem por evento de `estado.eventos` con `fuente` `radio` o `agente`: hora (HH:MM), emisor, `texto_original` (o el texto del agente), un botón ▶ si hay `audio_url` y la confianza como píldora (verde ≥ 0.8, ámbar ≥ 0.6, rojo < 0.6).
- Los mensajes del agente se distinguen: fondo distinto y etiqueta "CENTRAL · agente".
- Al recibir `{"tipo": "procesando"}`: un ítem temporal "Escuchando c04…" con animación.
- **Corregir** (solo en ítems con confianza < 0.8): botón ✎ que despliega dos `<select>` (emisor y lugar, con las opciones de `lugares.json`) y "Guardar" → `POST /api/eventos/{id}/corregir`.

**Subtítulos de radio** (la sala va a tener ruido: la demo tiene que entenderse **sin sonido**)
- Cada clip que suena y cada mensaje del agente aparece en grande sobre la parte de abajo del mapa: `151 → CENTRAL: "nos replegamos a Los Aromos…"`, por 6 s o hasta que llegue el siguiente.
- Los mensajes del agente van con otro color y el ícono 🤖.
- Para la mesa: audífonos para el juez + subtítulos para todos los demás.

**Audio**
- Mensaje `{"tipo": "radio"}` → `new Audio(audio_url).play()`. Encolar si ya hay uno sonando (que no se pisen).
- El navegador bloquea el audio hasta el primer clic: mostrar un botón grande "Iniciar consola" que lo desbloquea. Eso además le da un buen arranque a la demo.

**Teclas de la demo**
- `Espacio` → `POST /api/demo/siguiente`; si responde `audio_url`, reproducir el clip (es lo que "se escucha por la radio").
- `S` → `POST /api/reloj/saltar {"minutos": 6}`.
- `R` → confirmar en la misma página (no usar `confirm()`) y luego `POST /api/reset` + `POST /api/demo/reiniciar`.
- Ignorar las teclas cuando el foco está en un `<select>` o un `<input>`.

**Modo editor** (`/?editar=1`), para armar `lugares.json`
- Clic en el mapa → popup con `lat, lon` (5 decimales), un campo para el id y un botón "Copiar JSON" que copia `{"id": "...", "nombre": "...", "lat": .., "lon": ..}`.
- Dibuja los lugares actuales con su id para revisarlos.

## Estilo
- Fondo de consola oscuro en los paneles y mapa claro (los tiles de OSM se leen mejor).
- Tipografía grande: lo importante tiene que leerse desde un metro. Las alertas rojas en mayúsculas.
- Rojo **solo** para lo que necesita acción. Todo lo demás en tonos neutros.

## Criterios de aceptación
1. Con el servidor corriendo y `python -m estado.cargar_ejemplo`, el mapa cuenta la historia completa sin tocar nada: unidades que aparecen, foco que avanza, pedido que se abre y se cierra, sugerencia de evacuación.
2. Tecla S → en ≤ 1 s 151 aparece en rojo en el mapa y en ATENCIÓN.
3. Aprobar la evacuación cambia la tarjeta y la zona en ≤ 1 s.
4. Recargar la página a mitad de la demo recupera todo el estado.
5. El modo editor permite armar `lugares.json` completo en menos de 20 minutos.

## Plan de tareas
| # | Bloque | Tarea | Prompt para Sonnet |
|---|---|---|---|
| 1 | 1 (02:00) | `index.html` + `app.js` con el mapa centrado en Rodelillo y el **modo editor** | "Lee specs/00 §3 y specs/03. Implementa el mapa base y el modo editor (?editar=1)." |
| 2 | arranque | **Armar `data/lugares.json`** con `scripts/armar_lugares.html` (vista satelital, marcas arrastrables, revisa distancias y copia el JSON). Lo hacen las dos en el arranque. | — |
| 3 | 1 (02:30) | WebSocket + render de unidades, foco y pedidos desde `estado`. Probar con `POST /api/evento` a mano. | "Implementa la conexión WebSocket y el render de unidades, focos, personas y zonas según specs/03." |
| 4 | 2 (04:15) | Paneles ATENCIÓN y RADIO + teclas de la demo + botón Iniciar consola + cola de audio | "Implementa los paneles ATENCIÓN y RADIO, las teclas y la cola de audio según specs/03." |
| 5 | 3 | Corregir evento + tarjeta de sugerencia con Aprobar/Descartar | "Implementa la corrección de eventos y las tarjetas de sugerencia según specs/03." |
| 6 | 4 (Cony) | Pulido visual para la demo | — |
