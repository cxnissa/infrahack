// Canal 0 · mapa (spec 03, tarea 1): mapa base + modo editor (?editar=1)
const EDITAR = new URLSearchParams(location.search).get("editar") === "1";
const CENTRO_DEFECTO = [-33.054, -71.583];
const ZOOM_DEFECTO = 16;

let map;
let lugaresData = null;
const zonasCirculos = {};
const lugaresPorId = {};
const DEMO = new URLSearchParams(location.search).get("demo") === "1";

async function cargarLugares() {
  try {
    const r = await fetch("/data/lugares.json");
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch (e) {
    console.warn("No se pudo cargar /data/lugares.json, uso centro por defecto:", e);
    return null;
  }
}

function crearMapa(datos) {
  const centro = datos?.centro || CENTRO_DEFECTO;
  const zoom = datos?.zoom || ZOOM_DEFECTO;
  // padding: dibuja también fuera de la vista, para que nada aparezca recortado mientras el mapa se desliza
  map = L.map("mapa", { renderer: L.svg({ padding: 1 }) }).setView(centro, zoom);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    keepBuffer: 6, // precarga teselas alrededor: al deslizar el mapa no aparecen bordes vacíos
    attribution: "© OpenStreetMap",
  }).addTo(map);
}

// Capas fijas: zonas pobladas y grifos
function dibujarCapasFijas(datos) {
  if (!datos) return;
  for (const z of datos.zonas_pobladas || []) {
    zonasCirculos[z.id] = L.circle([z.lat, z.lon], { radius: z.radio_m, color: "#E5484D", weight: 1.5, opacity: 0, fillColor: "#E5484D", fillOpacity: 0, interactive: false })
      .bindTooltip(z.nombre).addTo(map);
  }
  for (const g of datos.grifos || []) {
    L.circleMarker([g.lat, g.lon], { radius: 5, color: "#0E1116", fillColor: "#5AA9E6", fillOpacity: 1, weight: 1.5 })
      .bindTooltip(g.nombre).addTo(map);
  }
}

// ---------- Modo editor ----------
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function dibujarLugaresEditor(datos) {
  if (!datos) return;
  const puntos = [
    ...(datos.lugares || []),
    ...(datos.grifos || []),
    ...(datos.zonas_pobladas || []),
  ];
  for (const p of puntos) {
    L.circleMarker([p.lat, p.lon], { radius: 6, color: "#b71c1c", fillColor: "#ff5252", fillOpacity: 0.9, weight: 1 })
      .bindTooltip(p.id, { permanent: true, direction: "right", className: "etiqueta-lugar" })
      .addTo(map);
  }
}

function activarEditor() {
  document.getElementById("modo-editor").hidden = false;
  map.on("click", (e) => {
    const lat = +e.latlng.lat.toFixed(5);
    const lon = +e.latlng.lng.toFixed(5);
    const cont = document.createElement("div");
    cont.className = "popup-editor";
    cont.innerHTML =
      `<b>${lat}, ${lon}</b><br>` +
      `<input class="f-id" placeholder="id (ej. aromos_p5)"><br>` +
      `<input class="f-nombre" placeholder="nombre"><br>` +
      `<button class="f-copiar">Copiar JSON</button> <span class="f-msg"></span>`;
    cont.querySelector(".f-copiar").addEventListener("click", async () => {
      const id = cont.querySelector(".f-id").value.trim();
      const nombre = cont.querySelector(".f-nombre").value.trim();
      const json = JSON.stringify({ id, nombre, lat, lon });
      const msg = cont.querySelector(".f-msg");
      try {
        await navigator.clipboard.writeText(json);
        msg.textContent = "¡Copiado!";
      } catch {
        msg.textContent = "No se pudo copiar";
        window.prompt("Copia el JSON:", json);
      }
    });
    L.popup().setLatLng(e.latlng).setContent(cont).openOn(map);
  });
}

// ---------- Render del estado (capas dinámicas) ----------
const COLOR_UNIDAD = { roja: "#E5484D", amarilla: "#E0A325", normal: "#E6E9EE" };
const RADIO_FOCO = { bajo: 40, medio: 70, alto: 110 };
let capaUnidades, capaFocos, capaPersonas;
let ultimoEstado = null;
let firmaAnterior = null; // para saber qué es nuevo y si hay que mover el mapa

function posDe(obj) {
  if (obj.lat != null && obj.lon != null) return [obj.lat, obj.lon];
  const l = lugaresPorId[obj.lugar_id];
  return l ? [l.lat, l.lon] : null;
}

// Los carros se desplazan hasta su nueva posición en vez de saltar (marcadores por id).
const marcadoresUnidad = {}; // id -> { m, clase, pos }
const DURACION_MOVER_MS = 1400;

function moverSuave(m, desde, hasta) {
  cancelAnimationFrame(m._anim);
  const t0 = performance.now();
  const paso = (ahora) => {
    const k = Math.min(1, (ahora - t0) / DURACION_MOVER_MS);
    const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; // ease-in-out
    m.setLatLng([desde[0] + (hasta[0] - desde[0]) * e, desde[1] + (hasta[1] - desde[1]) * e]);
    if (k < 1) m._anim = requestAnimationFrame(paso);
  };
  m._anim = requestAnimationFrame(paso);
}

function dibujarUnidades(est) {
  const vistos = new Set();
  for (const u of est.unidades || []) {
    const pos = posDe(u);
    if (!pos) continue;
    vistos.add(u.id);
    const color = COLOR_UNIDAD[u.alerta] || COLOR_UNIDAD.normal;
    const clase = (u.alerta === "roja" ? "unidad-roja" : "") + (u.estado === "en_ruta" ? " en-ruta" : "");
    let r = marcadoresUnidad[u.id];
    if (r && r.clase !== clase) { // la clase (parpadeo) solo se fija al crear: recrear en el mismo lugar
      cancelAnimationFrame(r.m._anim);
      capaUnidades.removeLayer(r.m);
      r = { ...r, m: null, desde: [r.m.getLatLng().lat, r.m.getLatLng().lng] };
    }
    if (!r || !r.m) {
      const m = L.circleMarker(r?.desde || pos, {
        radius: 11,
        color,
        weight: 3,
        dashArray: u.estado === "en_ruta" ? "4 4" : null,
        fillColor: color,
        fillOpacity: 0.85,
        className: clase.split(" ")[0],
      })
        .bindTooltip(esc(u.id), { permanent: true, direction: "right", offset: [10, 0], className: "etiqueta-unidad" })
        .addTo(capaUnidades);
      if (!r && !clase.startsWith("unidad-roja")) m.getElement()?.classList.add("capa-nueva");
      r = marcadoresUnidad[u.id] = { m, clase, pos: r?.pos || pos };
    }
    r.m.setStyle({ color, fillColor: color });
    if (r.pos[0] !== pos[0] || r.pos[1] !== pos[1]) {
      moverSuave(r.m, [r.m.getLatLng().lat, r.m.getLatLng().lng], pos);
      r.pos = pos;
    } else if (r.desde) {
      moverSuave(r.m, r.desde, pos);
    }
    delete r.desde;
  }
  for (const id of Object.keys(marcadoresUnidad)) {
    if (vistos.has(id)) continue;
    cancelAnimationFrame(marcadoresUnidad[id].m._anim);
    capaUnidades.removeLayer(marcadoresUnidad[id].m);
    delete marcadoresUnidad[id];
  }
}

// Lo que ya estaba dibujado (al redibujar por zoom no se vuelve a animar); lo nuevo aparece con un fundido.
let focosDibujados = new Set();

function dibujarFocos(est) {
  capaFocos.clearLayers();
  const dibujados = new Set();
  for (const f of est.focos || []) {
    const pos = posDe(f);
    if (!pos) continue;
    const kFoco = "f" + f.id, kFlecha = `a${f.id}>${f.hacia_lat},${f.hacia_lon}`;
    dibujados.add(kFoco).add(kFlecha);
    const nuevoFoco = !focosDibujados.has(kFoco), nuevaFlecha = !focosDibujados.has(kFlecha);
    L.circle(pos, {
      radius: RADIO_FOCO[f.intensidad] || RADIO_FOCO.medio,
      color: "#F26B1D",
      weight: 2,
      fillColor: "#F26B1D",
      fillOpacity: 0.5,
      className: nuevoFoco ? "foco foco-nuevo" : "foco",
    })
      .bindTooltip("Foco de fuego (" + esc(f.intensidad || "?") + ")")
      .addTo(capaFocos);
    if (f.hacia_lat != null && f.hacia_lon != null) {
      const fin = [f.hacia_lat, f.hacia_lon];
      const claseFlecha = nuevaFlecha ? "flecha-nueva" : "";
      L.polyline([pos, fin], { color: "#F26B1D", weight: 3, dashArray: "8 8", className: claseFlecha }).addTo(capaFocos);
      // punta de flecha calculada en píxeles (se redibuja al hacer zoom)
      const p1 = map.latLngToLayerPoint(pos);
      const p2 = map.latLngToLayerPoint(fin);
      const ang = Math.atan2(p2.y - p1.y, p2.x - p1.x);
      const lado = (d) =>
        map.layerPointToLatLng(L.point(p2.x - 16 * Math.cos(ang + d), p2.y - 16 * Math.sin(ang + d)));
      L.polyline([lado(0.45), fin, lado(-0.45)], { color: "#F26B1D", weight: 3, className: claseFlecha }).addTo(capaFocos);
    }
  }
  focosDibujados = dibujados;
}

function dibujarPersonas(est) {
  capaPersonas.clearLayers();
  for (const p of est.personas || []) {
    const pos = posDe(p);
    if (!pos) continue;
    L.marker(pos, {
      icon: L.divIcon({ className: "", html: '<div class="icono-personas"></div>', iconSize: [26, 26], iconAnchor: [13, 13] }),
    })
      .bindTooltip(esc(p.detalle || "Personas en riesgo"))
      .addTo(capaPersonas);
  }
}

function actualizarZonas(est) {
  const enRiesgo = new Set(
    (est.sugerencias || [])
      .filter((s) => s.tipo === "evacuacion" && s.estado !== "descartada")
      .map((s) => s.zona_id)
  );
  for (const [id, c] of Object.entries(zonasCirculos)) {
    if (enRiesgo.has(id)) c.setStyle({ opacity: 1, fillOpacity: 0.22 });
    else c.setStyle({ opacity: 0, fillOpacity: 0 }); // la zona poblada solo se ve cuando está en riesgo
  }
}

// Cuando algo aparece o se mueve, el mapa encuadra la acción con un movimiento lento.
// Si solo se desliza (mismo zoom), las capas aparecen y se mueven con el mapa. Si cambia el zoom, mientras vuela
// no se dibuja nada (las capas creadas a mitad de un vuelo quedan desfasadas) y aparecen al llegar.
let volando = false;
let timerVuelo = null;
let timerDeslizar = null;

function terminarVuelo() {
  if (!volando) return;
  volando = false;
  clearTimeout(timerVuelo);
  if (ultimoEstado) dibujarMapa(ultimoEstado, true);
}

function seguirNovedades(est) {
  const firma = {};
  for (const u of est.unidades || []) firma["u" + u.id] = posDe(u);
  for (const f of est.focos || []) firma["f" + f.id] = posDe(f);
  if (firmaAnterior) {
    const cambio = Object.entries(firma).some(([k, pos]) => {
      const antes = firmaAnterior[k];
      return pos && (!antes || antes[0] !== pos[0] || antes[1] !== pos[1]);
    });
    const puntos = Object.values(firma).filter(Boolean);
    for (const f of est.focos || []) if (f.hacia_lat != null) puntos.push([f.hacia_lat, f.hacia_lon]);
    if (cambio && puntos.length) {
      const b = L.latLngBounds(puntos);
      const margen = { paddingTopLeft: [230, 90], paddingBottomRight: [80, 60] }; // la leyenda y la etiqueta no tapan
      const z = Math.min(map.getZoom(), map.getBoundsZoom(b, false, L.point(310, 150)));
      if (z === map.getZoom()) {
        // mismo zoom: lo nuevo empieza a aparecer y, un instante después, el mapa se desliza (las capas se mueven con él)
        clearTimeout(timerDeslizar);
        timerDeslizar = setTimeout(() => map.fitBounds(b, { ...margen, maxZoom: z, animate: true, pan: { duration: 1.6, easeLinearity: 0.2 } }), 300);
      } else {
        // cambia el zoom: las capas dibujadas a mitad de un vuelo quedan desfasadas, así que primero vuela y después dibuja
        for (const r of Object.values(marcadoresUnidad)) { cancelAnimationFrame(r.m._anim); r.m.setLatLng(r.pos); }
        volando = true;
        map.once("moveend", terminarVuelo);
        timerVuelo = setTimeout(terminarVuelo, 3500); // por si el movimiento se interrumpe
        map.flyToBounds(b, { ...margen, maxZoom: z, duration: 2, easeLinearity: 0.15 });
      }
    }
  }
  firmaAnterior = firma;
}

// Capas del mapa. Focos y personas se redibujan solo si cambiaron (el estado llega cada 1 s).
let firmaCapas = "";
function dibujarMapa(est, forzar) {
  if (volando) return;
  dibujarUnidades(est);
  const f = JSON.stringify([est.focos, est.personas]);
  if (forzar || f !== firmaCapas) {
    firmaCapas = f;
    dibujarFocos(est);
    dibujarPersonas(est);
  }
  actualizarZonas(est);
}

function renderEstado(est) {
  ultimoEstado = est;
  seguirNovedades(est);
  dibujarMapa(est);
  renderAtencion(est);
  renderRadio(est);
  if (est.reloj) document.getElementById("reloj").textContent = est.reloj.slice(11, 16);
}

// ---------- Conexión ----------
function marcarConexion(ok) {
  const c = document.getElementById("conexion");
  c.className = ok ? "ok" : "caido";
  c.textContent = ok ? "● EN VIVO" : "Reconectando…";
}

function conectarWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => marcarConexion(true);
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.tipo === "estado") renderEstado(msg.estado);
    else if (msg.tipo === "procesando") marcarProcesando(msg.clip_id);
    else if (msg.tipo === "transcripcion") quitarProcesando(msg.clip_id);
    else if (msg.tipo === "radio") encolarAudio(msg.audio_url, { id: msg.id, para: msg.para, texto: msg.texto });
    else if (msg.tipo === "error") {
      toast(msg.mensaje || "Error");
      procesando = [];
      refrescarRadio();
    }
  };
  ws.onclose = () => {
    marcarConexion(false);
    setTimeout(conectarWS, 2000);
  };
  ws.onerror = () => ws.close();
}

// Estado de ejemplo (contrato §2) para ver el mapa sin motor: /?demo=1
function estadoDemo() {
  const l = (id) => lugaresPorId[id] || { lat: 0, lon: 0 };
  const con = (id) => ({ lugar_id: id, lat: l(id).lat, lon: l(id).lon });
  return {
    reloj: "2026-12-06T15:52:00",
    unidades: [
      { id: "151", estado: "en_lugar", alerta: "roja", ...con("aromos_p5") },
      { id: "141", estado: "en_lugar", alerta: null, ...con("acacias_p3") },
      { id: "61", estado: "en_ruta", alerta: "amarilla", ...con("camino_polvora") },
    ],
    focos: [
      {
        id: "foco_1", intensidad: "alto", ...con("pasaje_5"),
        hacia: "villa_alto_aromos", hacia_lat: l("villa_alto_aromos").lat, hacia_lon: l("villa_alto_aromos").lon,
      },
    ],
    personas: [{ id: "per_1", detalle: "vecinos en las casas de arriba", ...con("villa_alto_aromos") }],
    sugerencias: [{ id: "evac_villa_alto_aromos", tipo: "evacuacion", zona_id: "villa_alto_aromos", distancia_m: 140, estado: "pendiente", texto_borrador: "SOLICITUD SIMULADA a Senapred · Alerta de evacuación para Villa Alto Los Aromos. Incendio forestal a 140 m. Punto de encuentro: Cancha Rodelillo." }],
    pedidos: [{ id: "ped_1", emisor: "151", recurso: "agua", estado: "pendiente", min_esperando: 8.8, alerta: "roja" }],
    alertas: [{ id: "s1", tipo: "silencio", nivel: "roja", texto: "151 sin reportar hace 8 min", ref: "151" }],
    eventos: [
      { id: "ev_2", t: "2026-12-06T15:51:10", fuente: "agente", emisor: "Central", tipo: "mensaje_agente", texto_original: "151, repita ubicación." },
      { id: "ev_1", t: "2026-12-06T15:50:40", fuente: "radio", emisor: "151", tipo: "avance_fuego", texto_original: "Nos replegamos a Los Aromos…", confianza: 0.55, audio_url: "/audio/clips/c01.wav" },
      { id: "ev_0", t: "2026-12-06T15:41:10", fuente: "radio", emisor: "151", tipo: "llegada", texto_original: "Ciento cincuenta y uno a Central. En el lugar…", confianza: 0.86 },
    ],
  };
}

// ---------- Paneles ATENCIÓN y RADIO ----------
const $ = (id) => document.getElementById(id);
let procesando = [];
let firmaAtencion = "";

// Mientras se escucha o se transcribe el mensaje de una unidad, la tarjeta de evacuación pendiente no aparece:
// la operadora tiene que oír el mensaje completo antes de decidir.
function escuchandoUnidad() {
  return procesando.length > 0 || !!itemActual?.clip || colaAudio.some((i) => i.clip);
}

function refrescarAtencion() {
  firmaAtencion = "";
  if (ultimoEstado) renderAtencion(ultimoEstado);
}
let firmaRadio = "";
let idsRadio = new Set(); // mensajes que ya estaban en RADIO: solo los nuevos entran con animación

function hhmm(t) {
  return (t || "").slice(11, 16);
}

// Cada aviso en dos líneas cortas: quién/qué (arriba) y el tiempo o el detalle (abajo).
function itemAlerta(a, est) {
  const b = (x) => `<b>${esc(x)}</b>`;
  if (a.tipo === "silencio") {
    const u = (est.unidades || []).find((x) => x.id === a.ref);
    const min = u?.min_sin_reporte ?? String(a.texto).match(/hace (\d+) min/)?.[1];
    return { titulo: `${b(a.ref)} sin reportar`, sub: min != null ? `hace ${Math.floor(min)} min` : "" };
  }
  if (a.tipo === "pedido_sin_respuesta") {
    const p = (est.pedidos || []).find((x) => x.id === a.ref);
    if (p) return { titulo: `${b(p.emisor)} pide ${esc(p.recurso)}`, sub: `sin respuesta hace ${Math.floor(p.min_esperando || 0)} min` };
  }
  if (a.tipo === "evacuacion") {
    const sg = (est.sugerencias || []).find((x) => x.id === a.ref);
    if (sg) return {
      titulo: `${b(sg.zona_nombre || lugaresPorId[sg.zona_id]?.nombre || sg.zona_id)} · fuego a ${esc(sg.distancia_m)} m`,
      sub: "evaluar evacuación" + (String(a.texto).includes("personas") ? " · personas reportadas" : ""),
    };
  }
  if (a.tipo === "baja_confianza") {
    const ev = (est.eventos || []).find((x) => x.id === a.ref);
    return { titulo: `${b(ev?.emisor || "Una unidad")} no se entendió`, sub: "revisar el mensaje en RADIO" };
  }
  return { titulo: esc(a.texto), sub: "" };
}

const SIN_MOVIMIENTO = matchMedia("(prefers-reduced-motion: reduce)").matches;
const DESLIZAR = { duration: 380, easing: "cubic-bezier(.2,.7,.2,1)" };

// Reemplaza el contenido y desliza desde su posición anterior lo que ya estaba (por data-k).
function conDeslizamiento(cont, cambiar) {
  const antes = new Map();
  for (const el of cont.querySelectorAll("[data-k]")) antes.set(el.dataset.k, el.getBoundingClientRect().top);
  cambiar();
  if (SIN_MOVIMIENTO) return;
  for (const el of cont.querySelectorAll("[data-k]")) {
    const y0 = antes.get(el.dataset.k);
    if (y0 == null) continue;
    const dy = y0 - el.getBoundingClientRect().top;
    if (Math.abs(dy) > 1) el.animate([{ transform: `translateY(${dy}px)` }, { transform: "none" }], DESLIZAR);
  }
}

// Desliza un elemento entero cuando algo encima aparece o desaparece (p. ej. RADIO bajo el cuadro de audio).
function deslizarBloque(el, cambiar) {
  const y0 = el.getBoundingClientRect().top;
  cambiar();
  const dy = y0 - el.getBoundingClientRect().top;
  if (!SIN_MOVIMIENTO && Math.abs(dy) > 1) el.animate([{ transform: `translateY(${dy}px)` }, { transform: "none" }], DESLIZAR);
}

// Si entran varios a la vez, aparecen de a uno (más fácil de leer).
function escalonar(cont) {
  cont.querySelectorAll(".entra").forEach((el, i) => (el.style.animationDelay = `${0.18 + i * 0.6}s`));
}

let clavesAtencion = new Set(); // lo que ya estaba en pantalla: solo lo nuevo entra con animación

function renderAtencion(est) {
  const esperar = escuchandoUnidad();
  const sugs = (est.sugerencias || []).filter(
    (s) => (s.estado === "pendiente" && !esperar) || String(s.estado).startsWith("aprob"));
  const conTarjeta = new Set(sugs.map((s) => s.id));
  const items = [];
  const alertas = [...(est.alertas || [])].sort((a, b) => (b.nivel === "roja") - (a.nivel === "roja"));
  for (const a of alertas) {
    if (a.tipo === "evacuacion" && conTarjeta.has(a.ref)) continue; // ya está la tarjeta: no repetirla
    items.push({ clave: a.id, nivel: a.nivel, ...itemAlerta(a, est) });
  }
  for (const p of est.pedidos || []) {
    if (p.estado !== "pendiente") continue;
    if (p.alerta === "roja") continue; // ya sale como alerta roja (reglas.py): no repetirlo
    items.push({ clave: p.id, nivel: p.alerta, titulo: `<b>${esc(p.emisor)}</b> pide ${esc(p.recurso)}`, sub: `esperando respuesta · ${Math.floor(p.min_esperando || 0)} min` });
  }
  const firma = JSON.stringify([items, sugs]);
  if (firma === firmaAtencion) return;
  firmaAtencion = firma;
  const claves = new Set();
  const entra = (k) => (claves.add(k), clavesAtencion.has(k) ? "" : " entra");
  let html = sugs.map((s) => tarjetaSugerencia(s).replace('class="sug', `data-k="${esc(s.id)}" class="sug${entra(s.id + s.estado)}`)).join("");
  html += items
    .map((i) => `<div data-k="${esc(i.clave)}" class="atn ${esc(i.nivel || "")}${entra(i.clave)}"><div class="atn-t">${i.titulo}</div>` +
      (i.sub ? `<div class="atn-sub">${esc(i.sub)}</div>` : "") + `</div>`)
    .join("");
  clavesAtencion = claves;
  // el mapa avisa que hay una decisión esperando (borde rojo), solo mientras la tarjeta está a la vista
  $("cuerpo").classList.toggle("por-aprobar", sugs.some((s) => s.estado === "pendiente"));
  conDeslizamiento($("atencion"), () => ($("atencion").innerHTML = html || '<div class="vacio">Sin pendientes</div>'));
  escalonar($("atencion"));
}

function horaDecision(s) {
  if (s.t_decision) return hhmm(s.t_decision);
  const ev = (ultimoEstado?.eventos || []).find((e) => e.decision?.sugerencia_id === s.id);
  return ev ? hhmm(ev.t) : "";
}

function tarjetaSugerencia(s) {
  const zona = s.zona_nombre || lugaresPorId[s.zona_id]?.nombre;
  if (s.estado === "pendiente") {
    const personas = (ultimoEstado?.personas || []).some((p) => p.lugar_id === s.zona_id);
    const datos = [
      s.distancia_m != null ? `<span class="sug-dist">Fuego a ${esc(s.distancia_m)} m</span>` : "",
      personas ? "personas reportadas" : "",
    ].filter(Boolean).join(" · ");
    return (
      `<div class="sug"><div class="sug-cab"><span class="sug-tipo">Evacuación sugerida</span><span class="sim-tag">SIMULACIÓN</span></div>` +
      `<div class="sug-titulo">${zona ? esc(zona) : esc(s.texto_borrador || "")}` +
      (s.habitantes_aprox ? `<span class="sug-hab">~${esc(s.habitantes_aprox)} hab.</span>` : "") + `</div>` +
      (datos ? `<div class="sug-datos">${datos}</div>` : "") +
      `<div class="sug-pie"><span class="sug-pregunta">¿Solicitar a Senapred?</span><div class="sug-botones">` +
      `<button class="btn-descartar" data-sug="${esc(s.id)}" data-accion="descartar">Descartar</button>` +
      `<button class="btn-aprobar" data-sug="${esc(s.id)}" data-accion="aprobar">Aprobar</button>` +
      `</div></div></div>`
    );
  }
  const hora = horaDecision(s);
  return (
    `<div class="sug aprobada"><div class="sug-cab"><div>Solicitud enviada a Senapred</div><span class="sim-tag">SIMULADO</span></div>` +
    `<div class="sug-meta">${zona ? esc(zona) + " · " : ""}Aprobado por la operadora${hora ? " · " + esc(hora) : ""}</div></div>`
  );
}

function pildora(c) {
  const cls = c >= 0.8 ? "verde" : c >= 0.6 ? "ambar" : "rojo";
  return `<span class="pill ${cls}">${Math.round(c * 100)}%</span>`;
}

// Corrección de un evento: qué ítem se está editando y qué eligió la operadora
let editando = null; // {id, emisor, lugar_id}

function opciones(lista, actual) {
  return lista
    .map(([v, t]) => `<option value="${esc(v)}"${v === (actual ?? "") ? " selected" : ""}>${esc(t)}</option>`)
    .join("");
}

function editorCorreccion(e) {
  const unidades = [["", "(no se entendió)"], ["Central", "Central"]].concat(
    (lugaresData?.unidades || []).map((u) => [u.id, u.id])
  );
  const lugares = [["", "(sin lugar)"]].concat((lugaresData?.lugares || []).map((l) => [l.id, l.nombre]));
  return (
    `<div class="corregir" data-ev="${esc(e.id)}">` +
    `<label>Emisor <select class="sel-emisor">${opciones(unidades, editando.emisor)}</select></label>` +
    `<label>Lugar <select class="sel-lugar">${opciones(lugares, editando.lugar_id)}</select></label>` +
    `<button class="btn-guardar">Guardar</button></div>`
  );
}

function renderRadio(est) {
  const evs = (est.eventos || [])
    .filter((e) => e.fuente === "radio" || e.fuente === "agente")
    .filter((e) => !ocultosPorId.has(e.id) && !(e.fuente === "radio" && ocultosPorClip.has(e.audio_url)));
  const firma = JSON.stringify([
    evs.map((e) => [e.id, e.confianza, e.texto_original, e.detalle, e.audio_url, e.emisor, e.lugar_id, e.corregido]),
    procesando,
    editando,
  ]);
  actualizarBarra(est); // el texto del mensaje que suena puede llegar después de empezar el audio
  if (firma === firmaRadio) return; // no reconstruir cada segundo: se perdería el scroll
  firmaRadio = firma;
  let html = ""; // el aviso de que entra una transmisión ya está en el cuadro de arriba (barra de audio)
  const ids = new Set(evs.map((e) => e.id));
  for (const e of evs) {
    const agente = e.fuente === "agente";
    const quien = agente ? "CENTRAL · AGENTE" : esc(e.emisor || "¿?");
    const texto = e.texto_original || e.detalle || "(sin texto)";
    const lugar = e.lugar_id ? lugaresPorId[e.lugar_id]?.nombre || e.lugar_id : null;
    const dudoso = !agente && e.confianza != null && e.confianza < 0.8;
    html +=
      `<div data-k="${esc(e.id)}" class="msg ${agente ? "agente" : ""}${idsRadio.has(e.id) ? "" : " entra"}"><div class="cab">` +
      `<span>${esc(hhmm(e.t))}</span><b>${quien}</b>` +
      (e.audio_url ? `<button class="play" data-audio="${esc(e.audio_url)}">▶</button>` : "") +
      (!agente && e.confianza != null ? pildora(e.confianza) : "") +
      (e.corregido ? `<span class="corr">corregido</span>` : "") +
      (dudoso ? `<button class="play" data-corregir="${esc(e.id)}" title="Corregir">✎</button>` : "") +
      `</div>${esc(texto)}` +
      (lugar ? `<div class="cab">${esc(lugar)}</div>` : "") +
      (editando && editando.id === e.id ? editorCorreccion(e) : "") +
      `</div>`;
  }
  idsRadio = ids;
  conDeslizamiento($("radio"), () => ($("radio").innerHTML = html || '<div class="vacio">Sin mensajes</div>'));
  escalonar($("radio"));
}

function refrescarRadio() {
  firmaRadio = "";
  renderRadio(ultimoEstado || {});
  refrescarAtencion();
}

function marcarProcesando(clip) {
  if (!procesando.includes(clip)) procesando.push(clip);
  refrescarRadio();
  setTimeout(() => quitarProcesando(clip), 40000); // por si nunca llega la transcripción
}

function quitarProcesando(clip) {
  procesando = procesando.filter((c) => c !== clip);
  refrescarRadio();
}

// ---------- Audio (cola: que no se pisen) ----------
const colaAudio = [];
let sonando = false;
let audioActual = null;
let itemActual = null; // lo que suena ahora (para la barra de audio)
// El texto de un mensaje no se muestra hasta que su audio termina de sonar.
const ocultosPorId = new Set(); // mensajes del agente (id de evento)
const ocultosPorClip = new Set(); // clips de radio (audio_url)

// opciones: { id, para, texto } mensaje del agente (puede venir sin audio) · { clip: true } clip de radio · sin opciones = repetir (no oculta nada)
function encolarAudio(url, opc = {}) {
  if (!url && !opc.id) return;
  if (opc.id) ocultosPorId.add(opc.id);
  if (opc.clip && url) ocultosPorClip.add(url);
  colaAudio.push({ url, ...opc });
  siguienteAudio();
}

// Cuadro "quién está hablando": aparece bajo el título RADIO mientras suena un audio (o, si no hay audio,
// durante el tiempo que tardaría en decirse). No muestra el texto: el mensaje entra a la lista al terminar.
function actualizarBarra(est) {
  const barra = $("barra-audio");
  if (!itemActual) {
    if (!barra.hidden) deslizarBloque($("radio"), () => (barra.hidden = true));
    return;
  }
  let html, agente;
  if (itemActual.id) {
    agente = true;
    const para = itemActual.para && itemActual.para !== "todas" ? ` · para ${esc(itemActual.para)}` : "";
    html = `<b>CENTRAL · AGENTE</b> está hablando${para}`;
  } else {
    const evs = (est || ultimoEstado || {}).eventos || [];
    const ev = evs.find((e) => e.audio_url === itemActual.url);
    agente = ev?.fuente === "agente";
    html = agente
      ? `<b>CENTRAL · AGENTE</b> está hablando`
      : ev?.emisor
        ? `<b>${esc(ev.emisor)}</b> está transmitiendo por radio`
        : `Entra una transmisión de radio…`;
  }
  html = `<div class="ba-eq"><i></i><i></i><i></i><i></i><i></i></div><div>${html}</div>`;
  barra.className = agente ? "" : "radio";
  if (barra.dataset.html !== html) {
    barra.dataset.html = html;
    barra.innerHTML = html;
  } // sin reescribir cada segundo (reiniciaría la animación)
  if (barra.hidden) deslizarBloque($("radio"), () => (barra.hidden = false));
}

let timerSinAudio = null;

function olvidarAudios() {
  clearTimeout(timerSinAudio);
  itemActual = null;
  actualizarBarra();
  colaAudio.length = 0;
  ocultosPorId.clear();
  ocultosPorClip.clear();
  if (audioActual) audioActual.pause();
  audioActual = null;
  sonando = false;
}

// Cuánto dura "hablar" cuando no hay audio que suene: lo que tardaría en decirse el texto.
function duracionSinAudio(item) {
  return Math.min(8000, Math.max(2500, 1500 + (item.texto || "").length * 55));
}

function siguienteAudio() {
  if (sonando || !colaAudio.length) return;
  sonando = true;
  const item = colaAudio.shift();
  itemActual = item;
  actualizarBarra();
  refrescarAtencion();
  let terminado = false;
  const fin = () => {
    if (terminado || itemActual !== item) return; // ya terminó, o se reinició: no tocar el estado nuevo
    terminado = true;
    clearTimeout(timerSinAudio);
    audioActual = null;
    itemActual = null;
    sonando = false;
    if (item.id) ocultosPorId.delete(item.id);
    if (item.clip && item.url) ocultosPorClip.delete(item.url);
    refrescarRadio();
    siguienteAudio();
  };
  // Sin audio (falló el TTS, el navegador lo bloqueó o no cargó): el cuadro se muestra igual y se cierra solo.
  const sinAudio = () => {
    if (terminado || itemActual !== item) return;
    clearTimeout(timerSinAudio);
    timerSinAudio = setTimeout(fin, duracionSinAudio(item));
  };
  if (!item.url) return sinAudio();
  const a = new Audio(item.url);
  audioActual = a;
  a.onended = fin;
  a.onerror = sinAudio;
  a.play().catch(sinAudio);
}

// ---------- Teclas de la demo ----------
let toastTimer;
function toast(texto) {
  $("toast").textContent = texto;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").textContent = ""), 5000);
}

async function post(url, cuerpo) {
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo || {}),
    });
    if (!r.ok) throw new Error(r.status);
    return await r.json().catch(() => ({}));
  } catch (e) {
    toast(`Falló ${url} (${e.message})`);
    return null;
  }
}

function pedirConfirmacion(si) {
  $("confirmar").hidden = !si;
}

async function reiniciarTodo() {
  pedirConfirmacion(false);
  await post("/api/reset");
  await post("/api/demo/reiniciar");
  procesando = [];
  olvidarAudios();
  refrescarRadio();
}

document.addEventListener("keydown", async (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (!$("inicio").hidden) return; // consola sin iniciar
  const tag = (e.target.tagName || "").toLowerCase();
  if (tag === "select" || tag === "input" || tag === "textarea") return;
  const confirmando = !$("confirmar").hidden;
  if (e.key === "Escape") return pedirConfirmacion(false);
  if (e.key === "r" || e.key === "R") {
    e.preventDefault();
    if (confirmando) await reiniciarTodo();
    else pedirConfirmacion(true);
    return;
  }
  if (confirmando) return pedirConfirmacion(false);
  if (e.key === " ") {
    e.preventDefault();
    const r = await post("/api/demo/siguiente");
    if (r && r.audio_url) encolarAudio(r.audio_url, { clip: true });
    else if (r && r.accion === "fin") toast("Fin del guion (R para reiniciar)");
    else if (r && r.accion === "aprobar") {
      // paso "aprobar" del guion: aprueba la evacuación pendiente, igual que el clic de la operadora
      const s = (ultimoEstado?.sugerencias || []).find((x) => x.estado === "pendiente");
      if (s && escuchandoUnidad()) toast("Espera a que termine el mensaje de radio");
      else if (s) await post(`/api/sugerencias/${encodeURIComponent(s.id)}/aprobar`);
      else toast("No hay evacuación pendiente por aprobar");
    }
  } else if (e.key === "s" || e.key === "S") {
    await post("/api/reloj/saltar", { minutos: 9 });
  }
});

$("radio").addEventListener("click", async (e) => {
  const play = e.target.closest("[data-audio]");
  if (play) return encolarAudio(play.dataset.audio);
  const ed = e.target.closest("[data-corregir]");
  if (ed) {
    const id = ed.dataset.corregir;
    if (editando && editando.id === id) editando = null;
    else {
      const ev = (ultimoEstado?.eventos || []).find((x) => x.id === id);
      editando = { id, emisor: ev?.emisor ?? "", lugar_id: ev?.lugar_id ?? "" };
    }
    return refrescarRadio();
  }
  if (e.target.closest(".btn-guardar") && editando) {
    const cambios = { emisor: editando.emisor || null, lugar_id: editando.lugar_id || null };
    const id = editando.id;
    if (DEMO) {
      const ev = ultimoEstado.eventos.find((x) => x.id === id);
      Object.assign(ev, cambios, { corregido: true });
    } else if (!(await post(`/api/eventos/${encodeURIComponent(id)}/corregir`, cambios))) return;
    editando = null;
    refrescarRadio();
  }
});

$("radio").addEventListener("change", (e) => {
  if (!editando) return;
  if (e.target.matches(".sel-emisor")) editando.emisor = e.target.value;
  if (e.target.matches(".sel-lugar")) editando.lugar_id = e.target.value;
});

$("atencion").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-sug]");
  if (!b) return;
  const { sug, accion } = b.dataset;
  b.disabled = true;
  if (DEMO) {
    const s = ultimoEstado.sugerencias.find((x) => x.id === sug);
    s.estado = accion === "aprobar" ? "aprobada" : "descartada";
    s.t_decision = ultimoEstado.reloj;
    renderEstado(ultimoEstado);
    return;
  }
  const r = await post(`/api/sugerencias/${encodeURIComponent(sug)}/${accion}`);
  if (!r) b.disabled = false; // falló: que pueda reintentar
  // si salió bien, el siguiente mensaje "estado" por WebSocket cambia la tarjeta y la zona
});

// El navegador bloquea el audio hasta que la persona interactúa con la página. Sin pantalla de inicio:
// la primera tecla o clic (p. ej. el Espacio de la demo) desbloquea el audio con un sonido mudo.
const SILENCIO_WAV = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=";
function prepararInicio() {
  const desbloquear = () => {
    removeEventListener("keydown", desbloquear, true);
    removeEventListener("pointerdown", desbloquear, true);
    const a = new Audio(SILENCIO_WAV);
    a.muted = true;
    a.play().catch(() => {});
  };
  addEventListener("keydown", desbloquear, true);
  addEventListener("pointerdown", desbloquear, true);
}

async function iniciar() {
  prepararInicio();
  lugaresData = await cargarLugares();
  for (const k of ["lugares", "grifos", "zonas_pobladas"]) {
    for (const p of lugaresData?.[k] || []) lugaresPorId[p.id] = p;
  }
  crearMapa(lugaresData);
  dibujarCapasFijas(lugaresData);
  capaUnidades = L.layerGroup().addTo(map);
  capaFocos = L.layerGroup().addTo(map);
  capaPersonas = L.layerGroup().addTo(map);
  map.on("zoomend", () => !volando && ultimoEstado && dibujarFocos(ultimoEstado)); // la flecha depende del zoom
  if (EDITAR) {
    dibujarLugaresEditor(lugaresData);
    activarEditor();
  }
  if (DEMO) {
    renderEstado(estadoDemo());
    document.getElementById("conexion").textContent = "DEMO (datos de ejemplo)";
    return;
  }
  try {
    renderEstado(await (await fetch("/api/estado")).json());
  } catch (e) {
    console.warn("No se pudo leer /api/estado:", e);
  }
  conectarWS();
}

iniciar();
