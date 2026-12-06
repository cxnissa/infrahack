# Plan: consola de Canal 0 más seria y profesional (sin romper la lógica)

Para el agente que haga el rediseño. Lee CLAUDE.md primero. Tiempo máximo: **75 min**. Entrega del hackathon: domingo 13:00.

## Objetivo
Que la consola (`http://localhost:8000`) parezca una **central de despacho real** y no un prototipo: sobria, densa, legible a 2 metros (se muestra en un notebook en una mesa), con el rojo reservado para lo crítico. Hoy se ve "de juguete" por los emojis, los tamaños grandes, los bloques rojos que gritan, el mapa claro saturado y la falta de leyenda.

## Reglas duras (no negociables)
1. **Antes de empezar:** `git pull --rebase --autostash` y `git tag demo-ok` (si no existe). Si algo se rompe, se vuelve con `git checkout demo-ok -- web/`.
2. **Archivos que se pueden tocar:** el `<style>` de `web/index.html`, `web/style.css` y, en `web/app.js`, **solo textos dentro de templates y valores de color/estilo** (los cambios permitidos en app.js están listados abajo, uno por uno). Nada más.
3. **No tocar:** Python (`server.py`, `estado/*`, `voz/*`, `mcp_server.py`), `data/*`, la estructura de funciones de `app.js`, el orden de los elementos del DOM, ni los textos que el agente dice por radio.
4. **No renombrar ni quitar** ningún id, clase o atributo de esta lista (los usa `app.js`):
   - ids: `app`, `cuerpo`, `mapa`, `panel`, `atencion`, `radio`, `barra-audio`, `teclas`, `confirmar`, `toast`, `inicio`, `btn-inicio`, `reloj`, `conexion`, `modo-editor`.
   - clases generadas por JS: `msg`, `agente`, `cab`, `play`, `pill` (`verde`/`ambar`/`rojo`), `corr`, `vacio`, `atn` (`roja`/`amarilla`), `sug`, `sug-titulo`, `sug-dist`, `sug-botones`, `btn-aprobar`, `btn-descartar`, `aprobada`, `corregir`, `sel-emisor`, `sel-lugar`, `btn-guardar`, `ba-eq`, `radio` (en `#barra-audio`), `ok`/`caido` (en `#conexion`), `unidad-roja`, `foco`, `etiqueta-unidad`, `etiqueta-lugar`, `icono-personas`, `popup-editor`, `f-id`, `f-nombre`, `f-copiar`, `f-msg`, `enlace-cn`, `editor`.
   - atributos: `data-audio`, `data-corregir`, `data-sug`, `data-accion`, `hidden` (el JS muestra y oculta con `el.hidden`; mantener `[hidden] { display: none }` donde ya está).
5. **Comportamientos que deben seguir iguales** (son decisiones de producto, no bugs):
   - La tarjeta de evacuación **no aparece** mientras suena o se transcribe el mensaje de una unidad (`escuchandoUnidad()`).
   - El texto de un mensaje no aparece en RADIO hasta que su audio termina.
   - En RADIO hay **un solo** indicador de "quién habla" (`#barra-audio`).
   - Una unidad en rojo parpadea (`.unidad-roja`); el foco pulsa (`.foco`).
6. **`web/style.css` también lo usa `web/caja-negra.html`.** Después de cambiarlo, abrir `/caja-negra` y comprobar que se sigue viendo bien.
7. Un commit por paso, con mensaje claro. No hacer push sin que Cony lo pida.

## Cómo ver los cambios
- Servidor: `.venv/bin/python server.py` (si no está corriendo). Abrir `http://localhost:8000` con la herramienta de navegador y **sacar capturas uno mismo** (Cony lo autorizó).
- Sin gastar créditos de API: `http://localhost:8000/?demo=1` carga un estado de ejemplo fijo (`estadoDemo()` en app.js) con unidades, foco, tarjeta de evacuación y mensajes.
- Con la demo real: clic en "Iniciar consola", **R R**, **Espacio** (suena c05; al terminar aparece la tarjeta), **Aprobar**, **S** (la 151 queda en rojo). Esto llama a ElevenLabs y Mistral: hacerlo solo al principio (captura "antes") y al final (verificación).
- Capturas "antes" y "después" a 1440×900 (notebook) y 1920×1080 (proyector).

## Diagnóstico (captura de Cony, 6-dic 07:50)
1. **Rojo en todas partes:** tarjeta con borde rojo, botón Aprobar rojo, y debajo una alerta roja a pantalla completa que repite lo mismo en MAYÚSCULAS ("FUEGO A 250 M DE VILLA ALTO LOS AROMOS: ¿PEDIR EVACUACIÓN…"). Dos bloques para un solo hecho.
2. **Tipografía:** `system-ui` genérica, tamaños grandes (20 px en Atención, títulos de tarjeta 20 px), sin jerarquía clara; la hora y los ids de unidad no usan números monoespaciados.
3. **Emojis como íconos:** 🤖 en "CENTRAL · agente", ⚠️ para personas en el mapa, 📍 en el lugar. Se ven de juguete.
4. **Mapa:** teselas OSM estándar, claras y saturadas, compiten con los marcadores. Los círculos (foco naranja, zona en riesgo rojo) no se explican: falta leyenda.
5. **Encabezado:** "CANAL 0 · Incendio forestal Rodelillo" + link azul "Caja negra" + reloj; no se lee como barra de una consola (sin separación de estado, sin Cuerpo/incidente).
6. **Panel derecho:** "Sin pendientes", "ATENCIÓN", "RADIO" con fondos casi iguales; los mensajes de radio son cajas con mucho padding; la píldora de confianza verde chillón.
7. **Barra inferior de teclas:** útil para la demo, pero se ve como ayuda de desarrollo.

## Cambios, en orden de impacto (parar cuando se acabe el tiempo)

### 1. Paleta y tipografía (solo CSS) · 20 min
- Variables en `:root` de `style.css`: fondo grafito (`#0E1116`), paneles (`#151A21`), bordes finos (`#252C36`), texto (`#E6E9EE`), texto secundario (`#8B95A3`), **acento naranja fuego** (`#F26B1D`, el mismo de las slides), **rojo crítico** (`#E5484D`) solo para unidades en silencio y la evacuación pendiente, verde sobrio para "EN VIVO" y aprobada (`#3FB950`).
- Tipografía: **IBM Plex Sans** para texto e **IBM Plex Mono** para horas, ids de unidad, distancias y la píldora de confianza (`<link>` a Google Fonts en `index.html` y `caja-negra.html`, con fallback `system-ui`). `font-variant-numeric: tabular-nums` en horas y minutos.
- Escala: 13 / 15 / 18 / 22 px. Atención a 15 px, títulos de sección a 12 px en mayúsculas con `letter-spacing: .08em`.
- Esquinas a 4 px, bordes de 1 px en vez de fondos rellenos.
- Aceptación: no queda ningún color fuera de las variables; contraste ≥ 4.5:1 en texto normal.

### 2. Panel ATENCIÓN sin duplicar el grito · 15 min
- `.sug` (tarjeta pendiente): fondo de panel, borde izquierdo de 3 px rojo crítico, título 18 px, texto del borrador 14 px en color secundario, distancia en mono naranja. Botón **Aprobar** sólido (rojo crítico o blanco sobre oscuro), **Descartar** solo con borde.
- `.atn.roja`: dejar de ser bloque rojo sólido en mayúsculas. Fila compacta con borde izquierdo rojo, texto normal (no mayúsculas).
  - El `toUpperCase()` está en `renderAtencion` (app.js): **cambio permitido** = quitar las dos llamadas a `.toUpperCase()` de esa función. Nada más en esa función.
- `.atn.amarilla`: igual, con borde ámbar.
- `.sug.aprobada`: fila verde sobria "✔ Solicitud enviada a Senapred (SIMULADA) · aprobada por la operadora HH:MM".
- Aceptación: con la evacuación pendiente, el panel muestra la tarjeta y una fila de alerta, y la tarjeta es claramente lo principal.

### 3. Mapa oscuro + leyenda · 15 min
- **Cambio permitido en app.js** (`crearMapa`): URL de teselas a CARTO oscuro `https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png` con `attribution: "© OpenStreetMap © CARTO"` y `subdomains: "abcd"`. Si el contraste de calles queda muy bajo, probar `voyager` o `light_all` con `filter: saturate(.4) brightness(.9)` en `.leaflet-tile-pane` (CSS).
- **Cambios permitidos en app.js**, solo valores de color en: `COLOR_UNIDAD`, `dibujarFocos` (color/fillColor), `dibujarCapasFijas` y `actualizarZonas` (colores de zonas). Mantener las mismas propiedades y `className`.
- `.etiqueta-unidad`: mono, fondo `#0E1116`, borde 1 px, 13 px.
- Leyenda fija abajo a la izquierda del mapa, **solo HTML + CSS en `index.html`** dentro de `#mapa`'s contenedor (agregar un `<div id="leyenda">` después de `<div id="mapa"></div>`, posicionado con `position:absolute` sobre `#cuerpo`, que debe tener `position: relative`): Unidad · Unidad sin reportar · Foco y dirección · Zona en riesgo · Grifo · Personas en riesgo.
- Aceptación: a 2 m se distingue unidad, foco, zona y la flecha del avance.

### 4. Sin emojis · 10 min
- **Cambios permitidos en app.js** (solo el texto del template):
  - `"CENTRAL · agente 🤖"` → `"CENTRAL · AGENTE"` (en `renderRadio` y en `actualizarBarra`, 3 apariciones).
  - `📍` en `renderRadio` → quitar el emoji; el lugar queda como texto secundario.
  - `icono-personas`: reemplazar `⚠️` por un círculo/rombo hecho con CSS dentro del mismo `<div class="icono-personas"></div>` (ej. rombo naranja con borde blanco). Mantener la clase y el `divIcon`.
- `.ba-eq` (barra de audio): mantener la animación, colores de la paleta.
- Aceptación: `grep -n "🤖\|⚠️\|📍\|🔊" web/app.js web/index.html` sin resultados.

### 5. Encabezado y barra de teclas · 10 min
- Encabezado tipo consola: a la izquierda "CANAL 0" en mono + separador + "Incendio forestal · Rodelillo (simulación)"; a la derecha reloj en mono grande y "● EN VIVO" verde sobrio; "Caja negra" como link discreto con borde.
  - Solo texto/estructura del `<header>` en `index.html`, manteniendo `#reloj`, `#conexion`, `#modo-editor` y `.enlace-cn`.
- `#teclas`: más tenue (12 px, color secundario), o que se vea como barra de estado del sistema. **No quitarla:** Cony la usa en la demo.

## Verificación final (obligatoria antes de dar por terminado)
1. `.venv/bin/pytest -q tests` → 126 pasan. `node --check web/app.js` → OK.
2. `git diff --stat` solo muestra `web/index.html`, `web/style.css`, `web/app.js` (y `web/caja-negra.html` si se agregó la fuente). Revisar el diff de app.js línea por línea: solo los cambios permitidos de arriba.
3. Demo real en el navegador, con capturas:
   - Iniciar consola → R R → Espacio: aparece "151 está transmitiendo por radio"; la tarjeta de evacuación **no** aparece hasta que termina el audio; Central responde por radio.
   - Aprobar → la tarjeta pasa a aprobada; Central anuncia la solicitud a Senapred.
   - S → la 151 queda en rojo y parpadea; el agente la llama.
   - R R → todo vuelve a cero.
4. `?demo=1` y `/caja-negra` se ven bien. `?editar=1` sigue mostrando los puntos del editor.
5. Capturas a 1440×900 y 1920×1080: nada se corta, el panel derecho no tapa el mapa.
6. Contarle a Cony qué cambió, con capturas antes/después, y avisar que `web/*` es de Christel.

## Fuera de alcance
- Reordenar paneles, nuevas funciones, nuevos endpoints, animaciones nuevas, cambiar la lógica de qué se muestra o cuándo.
- Librerías nuevas (Tailwind, frameworks, skills de diseño que instalen hooks o scripts).
