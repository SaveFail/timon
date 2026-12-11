/* Timón — cliente. Sin framework, sin compilación: lo justo para que la cabina
   responda rápido y se pueda leer dentro de seis meses. */
"use strict";

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const $$ = (sel, raiz = document) => Array.from(raiz.querySelectorAll(sel));
const guardar = (clave, valor) => { try { localStorage.setItem("timon." + clave, JSON.stringify(valor)); } catch (_) {} };
const leer = (clave, porDefecto = null) => {
  try { const v = localStorage.getItem("timon." + clave); return v === null ? porDefecto : JSON.parse(v); }
  catch (_) { return porDefecto; }
};
const escapar = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const relativo = (segundos) => {
  if (!segundos) return "";
  const s = Math.max(1, Date.now() / 1000 - segundos);
  if (s < 60) return "hace un momento";
  if (s < 3600) return `hace ${Math.floor(s / 60)} min`;
  if (s < 86400) return `hace ${Math.floor(s / 3600)} h`;
  if (s < 86400 * 6) return `hace ${Math.floor(s / 86400)} d`;
  return new Date(segundos * 1000).toLocaleDateString("es-VE", { day: "numeric", month: "short" });
};

const estado = {
  vista: "tareas",
  tareas: [],
  filtro: leer("filtro", "abiertas"),
  modo: leer("modo", "separadas"),
  terminales: [],
  activa: null,
  paneles: new Map(),
  instantaneas: new Map(),
  flujoGlobal: null,
  sesiones: [],
  busqueda: "",
  modelos: [],
  hilo: leer("hilo", []),
  iaOcupada: false,
  tareasCargadas: false,
  tareaEditando: null,
  opencodeUrl: "",
  equipos: [],
  equipoEditando: null,
  enfoque: false,
};

/* ─────────────────────────── red ─────────────────────────── */
async function api(ruta, opciones = {}) {
  const respuesta = await fetch(ruta, {
    headers: opciones.cuerpo ? { "Content-Type": "application/json" } : undefined,
    body: opciones.cuerpo ? JSON.stringify(opciones.cuerpo) : undefined,
    method: opciones.metodo || (opciones.cuerpo ? "POST" : "GET"),
  });
  let datos = {};
  try { datos = await respuesta.json(); } catch (_) {}
  if (!respuesta.ok || datos.ok === false) {
    throw new Error(datos.error || `Error ${respuesta.status}`);
  }
  return datos;
}

function avisar(texto, tipo = "bien") {
  const caja = document.createElement("div");
  caja.className = "aviso" + (tipo === "malo" ? " malo" : "");
  caja.textContent = texto;
  $("#avisos").append(caja);
  setTimeout(() => { caja.style.opacity = "0"; caja.style.transition = "opacity .3s"; }, 3600);
  setTimeout(() => caja.remove(), 4000);
}

/* ─────────────────────────── vistas ─────────────────────────── */
const VISTAS = {
  tareas: { kicker: "Pendientes, en curso y hechas", titulo: "Tareas" },
  terminales: { kicker: "Varias a la vez · PTY real", titulo: "Terminales" },
  opencode: { kicker: "Tus sesiones, a un clic", titulo: "OpenCode" },
  equipos: { kicker: "Tus máquinas por SSH", titulo: "Equipos" },
  ia: { kicker: "Ollama · corre en tu equipo", titulo: "IA local" },
};

function ir(vista) {
  if (!VISTAS[vista]) return;
  if (estado.enfoque && vista !== "terminales") alternarEnfoque(false);
  estado.vista = vista;
  document.body.dataset.vista = vista;
  $$(".menu-item").forEach((b) => {
    const activo = b.dataset.ir === vista;
    b.classList.toggle("activo", activo);
    if (activo) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  $$(".vista").forEach((v) => v.classList.toggle("vista-activa", v.id === "vista-" + vista));
  $("#cab-titulo").textContent = VISTAS[vista].titulo;
  actualizarKicker();
  pintarAccionesCabecera();
  if (vista === "terminales") { requestAnimationFrame(ajustarTodo); }
  if (vista === "opencode" && !estado.sesiones.length) cargarSesiones();
  if (vista === "equipos") cargarEquipos();
  if (vista === "ia") { cargarModelos(); pintarHilo(); }
  if (vista === "tareas") pintarTareas();
}

function actualizarKicker() {
  const k = $("#cab-kicker");
  if (!k) return;
  if (estado.vista === "tareas") {
    const abiertas = estado.tareas.filter((t) => t.estado !== "hecha").length;
    const hechas = estado.tareas.length - abiertas;
    k.textContent = estado.tareas.length
      ? `${abiertas} abierta${abiertas === 1 ? "" : "s"}${hechas ? ` · ${hechas} cerrada${hechas === 1 ? "" : "s"}` : ""}`
      : "sin tareas todavía";
  } else if (estado.vista === "terminales") {
    const vivas = estado.terminales.filter((t) => estado.paneles.get(t.id)?.vivo).length;
    const modo = $("#paneles").classList.contains("modo-juntas") ? "juntas" : "separadas";
    k.textContent = `${vivas} viva${vivas === 1 ? "" : "s"} · ${modo}`;
  } else if (estado.vista === "opencode") {
    k.textContent = estado.sesiones.length ? `${estado.sesiones.length} sesiones` : "sin leer todavía";
  } else if (estado.vista === "equipos") {
    k.textContent = estado.equipos.length
      ? `${estado.equipos.length} equipo${estado.equipos.length === 1 ? "" : "s"}`
      : "sin equipos todavía";
  } else if (estado.vista === "ia") {
    const modelo = $("#modelo-ia")?.value;
    k.textContent = modelo ? `${modelo} · 127.0.0.1` : "Ollama · 127.0.0.1";
  }
}

function alternarEnfoque(activar) {
  const nuevo = activar === undefined ? !estado.enfoque : !!activar;
  if (nuevo && !estado.terminales.length) {
    avisar("Abre una terminal primero.", "malo");
    return;
  }
  estado.enfoque = nuevo;
  document.body.classList.toggle("enfoque", nuevo);
  $("#salir-enfoque").classList.toggle("oculto", !nuevo);
  const boton = $("#btn-enfoque span");
  if (boton) boton.textContent = nuevo ? "Salir" : "Enfocar";
  const activo = estado.paneles.get(estado.activa);
  $("#enfoque-nombre").textContent = activo ? activo.ficha.titulo : "Terminal";
  requestAnimationFrame(() => {
    ajustarTodo();
    setTimeout(ajustarTodo, 120);
    if (nuevo && activo && activo.vivo) activo.terminal.focus();
  });
}

function pintarAccionesCabecera() {
  const caja = $("#cab-acciones");
  const conDictado = estado.vista === "tareas" || estado.vista === "ia";
  caja.innerHTML = conDictado ? `
    <button class="boton-suave" data-mic>
      <svg><use href="#i-mic"/></svg><span>Dictar</span>
    </button>` : "";
}

/* ─────────────────────────── tareas ─────────────────────────── */
async function cargarTareas() {
  try {
    const datos = await api("/api/tareas");
    estado.tareas = datos.tareas || [];
  } catch (e) {
    avisar("No pude leer las tareas: " + e.message, "malo");
    estado.tareas = [];
  }
  estado.tareasCargadas = true;
  pintarTareas();
}

function progresoTarea(t) {
  const pasos = t.pasos || [];
  if (pasos.length) {
    const hechos = pasos.filter((p) => p.hecho).length;
    return { hechos, total: pasos.length, pct: Math.round((hechos / pasos.length) * 100) };
  }
  return { hechos: 0, total: 0, pct: t.estado === "hecha" ? 100 : 0 };
}

function pintarTareas() {
  const lista = $("#lista-tareas");
  const todas = estado.tareas;
  const abiertas = todas.filter((t) => t.estado !== "hecha");
  const hechas = todas.filter((t) => t.estado === "hecha");
  const curso = abiertas.filter((t) => t.estado === "curso");
  const pendientes = abiertas.filter((t) => t.estado === "pendiente");

  $("#res-hechas").textContent = hechas.length;
  $("#res-curso").textContent = curso.length;
  $("#res-pendientes").textContent = pendientes.length;
  const etiquetas = $$(".resumen-cifras .cifra span");
  etiquetas[0].textContent = hechas.length === 1 ? "hecha" : "hechas";
  etiquetas[1].textContent = "en curso";
  etiquetas[2].textContent = pendientes.length === 1 ? "pendiente" : "pendientes";
  $("#cuenta-tareas").textContent = abiertas.length;
  $("#cuenta-tareas").classList.toggle("oculto", !abiertas.length);

  $(".resumen").classList.toggle("oculto", !todas.length);
  const pct = todas.length ? Math.round((hechas.length / todas.length) * 100) : 0;
  $("#res-porcentaje").innerHTML = `${pct}<small>%</small>`;
  $("#res-anillo").style.setProperty("--p", pct);
  $("#res-barra").style.width = pct + "%";
  const pasosSueltos = abiertas.reduce((n, t) => n + (t.pasos || []).filter((p) => !p.hecho).length, 0);
  actualizarKicker();
  $("#res-frase").textContent = todas.length
    ? `${hechas.length} de ${todas.length} cerradas${pasosSueltos ? ` · ${pasosSueltos} ${pasosSueltos === 1 ? "paso suelto" : "pasos sueltos"}` : ""}.`
    : "Sin tareas todavía. La primera la pones tú.";

  let visibles = estado.filtro === "hechas" ? hechas : estado.filtro === "todas" ? todas : abiertas;
  const orden = { curso: 0, pendiente: 1, hecha: 2 };
  visibles = visibles.slice().sort((a, b) =>
    (orden[a.estado] - orden[b.estado]) || ((b.actualizada || 0) - (a.actualizada || 0)));

  lista.innerHTML = visibles.map(htmlTarea).join("");
  $("#tareas-vacio").classList.toggle("oculto", !estado.tareasCargadas || visibles.length > 0);
  if (!visibles.length) {
    const vacio = $("#tareas-vacio");
    const hecho = estado.filtro === "hechas";
    $("h2", vacio).textContent = hecho ? "Todavía nada cerrado" : "Nada pendiente";
    $("p", vacio).textContent = hecho
      ? "Cuando termines una tarea aparecerá aquí, tachada."
      : "Escribe arriba o dicta lo siguiente que tengas entre manos.";
  }
}

function htmlTarea(t) {
  const p = progresoTarea(t);
  const proyecto = t.proyecto ? `<span class="etiqueta">${escapar(t.proyecto)}</span>` : "";
  const pasos = (t.pasos || []).map((paso, i) => `
    <button class="paso ${paso.hecho ? "hecho" : ""}" data-paso="${i}" type="button">
      <span class="punto"><svg><use href="#i-check"/></svg></span>
      <span class="texto-paso">${escapar(paso.texto)}</span>
    </button>`).join("");
  const barra = p.total ? `
    <div class="progreso-tarea">
      <div class="barra"><i style="width:${p.pct}%"></i></div>
      <span>${p.hechos}/${p.total}</span>
    </div>` : "";
  return `
  <article class="tarea ${t.estado === "hecha" ? "hecha" : ""} ${t.estado === "curso" ? "en-curso" : ""}" data-id="${t.id}">
    <button class="check" data-accion="estado" title="${t.estado === "hecha" ? "Reabrir" : "Dar por hecha"}" aria-label="Cambiar estado">
      <svg><use href="#i-check"/></svg>
    </button>
    <div class="cuerpo-tarea">
      <div class="linea-tarea">
        <h3 class="titulo" data-titulo>${escapar(t.titulo)}</h3>
        ${proyecto}
        <div class="tarea-acciones">
          <button data-accion="curso" title="${t.estado === "curso" ? "Quitar de en curso" : "Poner en curso"}" aria-label="En curso">
            <svg><use href="#i-reloj"/></svg>
          </button>
          <button data-accion="editar" title="Editar título" aria-label="Editar">
            <svg><use href="#i-lapiz"/></svg>
          </button>
          <button data-accion="borrar" class="borrar" title="Borrar" aria-label="Borrar">
            <svg><use href="#i-borrar"/></svg>
          </button>
        </div>
      </div>
      ${t.nota ? `<p class="nota">${escapar(t.nota)}</p>` : ""}
      ${pasos ? `<div class="pasos">${pasos}</div>` : ""}
      <div class="pie-tarea">
        ${barra}
        <button class="anadir-paso" data-accion="paso" type="button">
          <svg><use href="#i-mas"/></svg> Paso
        </button>
        ${t.proyecto ? `<span class="etiqueta etiqueta-pie">${escapar(t.proyecto)}</span>` : ""}
      </div>
    </div>
  </article>`;
}

function tareaPorId(id) { return estado.tareas.find((t) => t.id === id); }

async function guardarTarea(t, cambios) {
  const datos = await api("/api/tareas/" + t.id, { cuerpo: cambios, metodo: "POST" });
  Object.assign(t, datos.tarea);
  pintarTareas();
}

async function alClicTarea(evento) {
  const boton = evento.target.closest("[data-accion], [data-paso]");
  if (!boton) return;
  const tarjeta = boton.closest(".tarea");
  const t = tareaPorId(tarjeta.dataset.id);
  if (!t) return;

  if (boton.dataset.paso !== undefined) {
    const indice = Number(boton.dataset.paso);
    const pasos = (t.pasos || []).map((p, i) => i === indice ? { ...p, hecho: !p.hecho } : p);
    guardarTarea(t, { pasos });
    return;
  }

  const accion = boton.dataset.accion;
  if (accion === "estado") {
    guardarTarea(t, { estado: t.estado === "hecha" ? "pendiente" : "hecha" });
  } else if (accion === "curso") {
    guardarTarea(t, { estado: t.estado === "curso" ? "pendiente" : "curso" });
  } else if (accion === "borrar") {
    if (!confirm(`¿Borrar «${t.titulo}»?`)) return;
    try {
      await api("/api/tareas/" + t.id, { metodo: "DELETE" });
      estado.tareas = estado.tareas.filter((x) => x.id !== t.id);
      pintarTareas();
      avisar("Tarea borrada.");
    } catch (e) { avisar(e.message, "malo"); }
  } else if (accion === "editar") {
    abrirDialogoTarea(t);
  } else if (accion === "paso") {
    if ($(".form-paso", tarjeta)) { $(".form-paso input", tarjeta).focus(); return; }
    const form = document.createElement("form");
    form.className = "form-paso";
    form.innerHTML = `<input type="text" placeholder="Nuevo paso…" maxlength="300"><button class="boton-suave pequeno" type="submit">Añadir</button>`;
    $(".pie-tarea", tarjeta).before(form);
    $("input", form).focus();
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const texto = $("input", form).value.trim();
      if (!texto) { form.remove(); return; }
      try { await guardarTarea(t, { pasos: [...(t.pasos || []), { texto, hecho: false }] }); }
      catch (e) { avisar(e.message, "malo"); }
    });
    $("input", form).addEventListener("keydown", (ev) => { if (ev.key === "Escape") form.remove(); });
  }
}

function abrirDialogoTarea(tarea = null) {
  estado.tareaEditando = tarea ? tarea.id : null;
  const formulario = $("#form-tarea-editar");
  const dialogo = $("#dialogo-tarea");
  formulario.reset();
  formulario.elements.titulo.value = tarea ? tarea.titulo : $("#entrada-tarea").value.trim();
  formulario.elements.proyecto.value = tarea ? tarea.proyecto || "" : "";
  formulario.elements.nota.value = tarea ? tarea.nota || "" : "";
  $("h2", dialogo).textContent = tarea ? "Editar tarea" : "Nueva tarea";
  dialogo.showModal();
  setTimeout(() => formulario.elements.titulo.focus(), 40);
}

async function guardarDialogoTarea(evento) {
  evento.preventDefault();
  const formulario = $("#form-tarea-editar");
  const datos = new FormData(formulario);
  const cuerpo = {
    titulo: String(datos.get("titulo") || "").trim(),
    proyecto: String(datos.get("proyecto") || "").trim(),
    nota: String(datos.get("nota") || "").trim(),
  };
  if (!cuerpo.titulo) { avisar("La tarea necesita un título.", "malo"); return; }
  try {
    if (estado.tareaEditando) {
      const tarea = tareaPorId(estado.tareaEditando);
      if (tarea) await guardarTarea(tarea, cuerpo);
    } else {
      const respuesta = await api("/api/tareas", { cuerpo });
      estado.tareas.unshift(respuesta.tarea);
      estado.filtro = "abiertas";
      guardar("filtro", estado.filtro);
      $$("#filtros .filtro").forEach((b) => b.classList.toggle("activo", b.dataset.filtro === estado.filtro));
      $("#entrada-tarea").value = "";
      pintarTareas();
      avisar("Tarea creada.");
    }
    $("#dialogo-tarea").close();
  } catch (e) { avisar(e.message, "malo"); }
}

async function crearTarea(titulo) {
  const texto = (titulo || "").trim();
  if (!texto) return;
  try {
    const datos = await api("/api/tareas", { cuerpo: { titulo: texto } });
    estado.tareas.unshift(datos.tarea);
    estado.filtro = "abiertas";
    guardar("filtro", estado.filtro);
    $$("#filtros .filtro").forEach((b) => b.classList.toggle("activo", b.dataset.filtro === estado.filtro));
    pintarTareas();
    avisar("Anotado.");
  } catch (e) { avisar(e.message, "malo"); }
}

/* ─────────────────────────── terminales ─────────────────────────── */
const TEMA_TERMINAL = {
  background: "#17110e", foreground: "#e8ddc9", cursor: "#c19a5b", cursorAccent: "#17110e",
  selectionBackground: "rgba(193,154,91,.3)",
  black: "#1d1612", red: "#cf7a63", green: "#a2c28b", yellow: "#d9b77c",
  blue: "#93aec9", magenta: "#c99fba", cyan: "#93c5bf", white: "#e8ddc9",
  brightBlack: "#766250", brightRed: "#e5907a", brightGreen: "#bcd9a5", brightYellow: "#ecd3a4",
  brightBlue: "#aec9e2", brightMagenta: "#ddb7d0", brightCyan: "#aedcd6", brightWhite: "#fff7ea",
};

async function cargarTerminales() {
  try {
    const datos = await api("/api/terminales");
    estado.terminales = (datos.terminales || []).filter((t) => t.viva);
  } catch (e) {
    avisar("No pude listar las terminales: " + e.message, "malo");
  }
  estado.terminales.forEach((t) => crearPanel(t, true));
  if (estado.terminales.length) {
    const viva = estado.terminales.find((t) => t.viva) || estado.terminales[0];
    activarTerminal(viva.id);
  }
  pintarPestanas();
  actualizarVacioTerminales();
}

async function abrirTerminal(opciones = {}) {
  try {
    const datos = await api("/api/terminales", {
      cuerpo: {
        titulo: opciones.titulo || "",
        cwd: opciones.cwd || "",
        argv: opciones.argv || null,
        origen: opciones.origen || "shell",
      },
    });
    const ficha = datos.terminal;
    estado.terminales.push(ficha);
    crearPanel(ficha, true);
    activarTerminal(ficha.id);
    pintarPestanas();
    actualizarVacioTerminales();
    ir("terminales");
    return ficha;
  } catch (e) {
    avisar(e.message, "malo");
    return null;
  }
}

function crearPanel(ficha, conectar = true) {
  if (estado.paneles.has(ficha.id)) return estado.paneles.get(ficha.id);
  const panel = document.createElement("div");
  panel.className = "panel";
  panel.dataset.id = ficha.id;
  panel.innerHTML = `
    <div class="panel-cabecera">
      <i class="punto-vivo ${ficha.viva ? "" : "apagado"}"></i>
      <span class="panel-titulo"></span>
      <span class="panel-cwd"></span>
      <div class="panel-acciones">
        <button data-panel="compartir" title="Compartir enlace"><svg><use href="#i-compartir"/></svg></button>
        <button data-panel="cerrar" title="Cerrar"><svg><use href="#i-cerrar"/></svg></button>
      </div>
    </div>
    <div class="marco-terminal"></div>`;
  $(".panel-titulo", panel).textContent = ficha.titulo;
  $(".panel-cwd", panel).textContent = ficha.cwd;
  $("#paneles").append(panel);

  const terminal = new Terminal({
    fontFamily: '"JetBrains Mono", monospace',
    fontSize: 13,
    lineHeight: 1.28,
    cursorBlink: true,
    cursorStyle: "bar",
    scrollback: 6000,
    theme: TEMA_TERMINAL,
    allowTransparency: false,
  });
  const ajuste = new FitAddon.FitAddon();
  terminal.loadAddon(ajuste);
  terminal.open($(".marco-terminal", panel));

  const registro = { ficha, panel, terminal, ajuste, vivo: ficha.viva, buffer: "", temporizador: null, observador: null };
  estado.paneles.set(ficha.id, registro);

  terminal.onData((d) => {
    registro.buffer += d;
    clearTimeout(registro.temporizador);
    registro.temporizador = setTimeout(() => enviarEntrada(ficha.id, registro), 14);
  });

  panel.addEventListener("mousedown", () => {
    if (estado.activa !== ficha.id) activarTerminal(ficha.id);
  });
  panel.addEventListener("click", (ev) => {
    const boton = ev.target.closest("[data-panel]");
    if (!boton) return;
    if (boton.dataset.panel === "cerrar") cerrarTerminal(ficha.id);
    if (boton.dataset.panel === "compartir") compartirTerminal(ficha.id);
  });

  const observar = () => {
    if (!registro.observador) {
      registro.observador = new ResizeObserver(() => ajustarPanel(ficha.id));
      registro.observador.observe($(".marco-terminal", panel));
    }
  };
  observar();
  setTimeout(() => ajustarPanel(ficha.id), 60);

  const guardada = estado.instantaneas.get(ficha.id);
  if (guardada) {
    estado.instantaneas.delete(ficha.id);
    aplicarSnapshot(registro, guardada);
  } else if (!ficha.viva) {
    marcarApagada(registro);
  } else {
    setTimeout(() => {
      const marco = $(".marco-terminal", panel);
      if (!registro.conSalida && marco) marco.classList.add("mudo");
    }, 1400);
  }
  ajustarPanel(ficha.id);
  return registro;
}

function aplicarSnapshot(registro, dato) {
  registro.terminal.reset();
  if (dato.historial) registro.terminal.write(dato.historial);
  registro.conSalida = !!dato.historial;
  const marco = $(".marco-terminal", registro.panel);
  if (marco) marco.classList.toggle("mudo", !dato.historial && dato.viva !== false);
  if (dato.viva === false) {
    marcarApagada(registro, dato.codigo);
  } else {
    registro.vivo = true;
    $(".punto-vivo", registro.panel)?.classList.remove("apagado");
  }
  ajustarPanel(registro.ficha.id);
}

function marcarApagada(registro, codigo) {
  registro.vivo = false;
  try { registro.terminal.options.disableStdin = true; } catch (_) {}
  registro.panel.classList.add("apagada");
  $(".punto-vivo", registro.panel)?.classList.add("apagado");
  const pestana = $(`.pestana[data-id="${registro.ficha.id}"] .punto-vivo`);
  if (pestana) pestana.classList.add("apagado");
  const titulo = $(".panel-titulo", registro.panel);
  if (titulo && !titulo.textContent.includes("terminada")) {
    titulo.textContent += " · terminada";
  }
}

function conectarGlobal() {
  if (estado.flujoGlobal) return;
  const flujo = new EventSource("/api/flujo");
  estado.flujoGlobal = flujo;
  flujo.onopen = () => setTimeout(sincronizarVivas, 500);
  flujo.onmessage = (mensaje) => {
    let dato;
    try { dato = JSON.parse(mensaje.data); } catch (_) { return; }
    if (dato.tipo === "listo") {
      estado.instantaneas.set(dato.id, dato);
      const registro = estado.paneles.get(dato.id);
      if (registro) {
        estado.instantaneas.delete(dato.id);
        aplicarSnapshot(registro, dato);
      }
    } else if (dato.tipo === "salida") {
      const registro = estado.paneles.get(dato.id);
      if (!registro) return;
      registro.conSalida = true;
      $(".marco-terminal", registro.panel)?.classList.remove("mudo");
      registro.terminal.write(dato.d);
    } else if (dato.tipo === "fin") {
      const registro = estado.paneles.get(dato.id);
      if (registro) marcarApagada(registro, dato.codigo);
    }
  };
}

async function sincronizarVivas() {
  try {
    const datos = await api("/api/terminales");
    const vivas = new Set((datos.terminales || []).map((t) => t.id));
    estado.paneles.forEach((registro, id) => {
      if (registro.vivo && !vivas.has(id)) marcarApagada(registro);
    });
  } catch (_) {}
}

async function enviarEntrada(id, registro) {
  if (!registro.buffer || !registro.vivo) { registro.buffer = ""; return; }
  const datos = registro.buffer;
  registro.buffer = "";
  try {
    await api(`/api/terminales/${id}/entrada`, { cuerpo: { datos } });
  } catch (e) {
    // la terminal se cerró mientras escribías: no hace falta gritar
  }
}

function ajustarPanel(id) {
  const registro = estado.paneles.get(id);
  if (!registro) return;
  const marco = $(".marco-terminal", registro.panel);
  if (!marco || !marco.offsetWidth || !marco.offsetHeight) return;
  try { registro.ajuste.fit(); } catch (_) { return; }
  const { cols, rows } = registro.terminal;
  if (cols !== registro.ultimasCols || rows !== registro.ultimasFilas) {
    registro.ultimasCols = cols;
    registro.ultimasFilas = rows;
    api(`/api/terminales/${id}/tamano`, { cuerpo: { cols, filas: rows } }).catch(() => {});
  }
}

function ajustarTodo() {
  estado.paneles.forEach((_, id) => ajustarPanel(id));
}

function activarTerminal(id) {
  estado.activa = id;
  const nombre = estado.paneles.get(id)?.ficha.titulo;
  if (nombre) $("#enfoque-nombre").textContent = nombre;
  estado.paneles.forEach((registro, clave) => {
    registro.panel.classList.toggle("activo", clave === id);
  });
  pintarPestanas();
  requestAnimationFrame(() => {
    ajustarPanel(id);
    const registro = estado.paneles.get(id);
    if (registro && registro.vivo) registro.terminal.focus();
    else if (registro) registro.terminal.blur();
  });
}

function pintarPestanas() {
  const caja = $("#pestanas");
  caja.innerHTML = estado.terminales.map((t) => `
    <div class="pestana ${t.id === estado.activa ? "activa" : ""}" data-id="${t.id}">
      <button class="activar-pestana" role="tab" aria-selected="${t.id === estado.activa}">
        <i class="punto-vivo ${estado.paneles.get(t.id)?.vivo ? "" : "apagado"}"></i>
        <span class="nombre-pestana">${escapar(t.titulo)}</span>
      </button>
      <button class="cerrar-pestana" data-cerrar="${t.id}" aria-label="Cerrar ${escapar(t.titulo)}" title="Cerrar">
        <svg><use href="#i-cerrar"/></svg>
      </button>
    </div>`).join("");
  $("#cuenta-terminales").textContent = estado.terminales.filter((t) => estado.paneles.get(t.id)?.vivo).length || 0;
  $("#cuenta-terminales").classList.toggle("oculto", !estado.terminales.length);
  actualizarKicker();
}

function actualizarVacioTerminales() {
  $("#terminal-vacio").classList.toggle("oculto", estado.terminales.length > 0);
  $("#teclas-movil")?.classList.toggle("sin-terminal", estado.terminales.length === 0);
}

const TECLAS_MOVIL = [
  ["Esc", "\u001b"], ["Tab", "\t"],
  ["↑", "\u001b[A"], ["↓", "\u001b[B"], ["←", "\u001b[D"], ["→", "\u001b[C"],
  ["Ctrl+C", "\u0003"], ["Ctrl+D", "\u0004"], ["Ctrl+Z", "\u001a"],
  ["Ctrl+L", "\u000c"], ["Ctrl+U", "\u0015"],
  ["|", "|"], ["/", "/"], ["-", "-"], ["_", "_"], ["~", "~"],
];

function crearTeclasMovil() {
  const fila = $("#teclas-fila");
  if (!fila) return;
  fila.innerHTML = TECLAS_MOVIL.map(([rotulo], i) =>
    `<button type="button" class="tecla" data-tecla="${i}">${escapar(rotulo)}</button>`).join("");
}

async function enviarDatosTerminal(datos) {
  if (!estado.activa || !estado.paneles.get(estado.activa)?.vivo) {
    avisar("Abre una terminal primero.", "malo");
    return;
  }
  try {
    await api(`/api/terminales/${estado.activa}/entrada`, { cuerpo: { datos } });
  } catch (e) {
    avisar(e.message, "malo");
  }
}

function iniciarTeclasMovil() {
  crearTeclasMovil();
  $("#teclas-fila")?.addEventListener("click", (e) => {
    const boton = e.target.closest("[data-tecla]");
    if (boton) enviarDatosTerminal(TECLAS_MOVIL[Number(boton.dataset.tecla)][1]);
  });
  $("#form-comando-movil")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const entrada = $("#comando-movil");
    const texto = entrada.value;
    if (!texto.trim()) return;
    enviarDatosTerminal(texto + "\r");
    entrada.value = "";
    entrada.focus();
  });
}

function esIOS() {
  return /iphone|ipad|ipod/i.test(navigator.userAgent)
    || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}

function enStandalone() {
  return window.navigator.standalone === true
    || window.matchMedia("(display-mode: standalone)").matches;
}

function mostrarInstalarIOS() {
  const caja = $("#instalar-ios");
  if (!caja || !esIOS() || enStandalone() || leer("instalar-ios-oculto", false)) return;
  caja.classList.remove("oculto");
}

async function cerrarTerminal(id) {
  const registro = estado.paneles.get(id);
  if (!registro) return;
  if (registro.vivo && !confirm("¿Cerrar esta terminal? Se detendrá lo que esté corriendo.")) return;
  try { await api(`/api/terminales/${id}`, { metodo: "DELETE" }); } catch (_) {}
  if (registro.observador) registro.observador.disconnect();
  registro.terminal.dispose();
  registro.panel.remove();
  estado.paneles.delete(id);
  estado.terminales = estado.terminales.filter((t) => t.id !== id);
  if (estado.activa === id) {
    const siguiente = estado.terminales.find((t) => estado.paneles.get(t.id)?.vivo) || estado.terminales[0];
    estado.activa = siguiente ? siguiente.id : null;
    if (siguiente) activarTerminal(siguiente.id);
  }
  pintarPestanas();
  actualizarVacioTerminales();
  if (estado.enfoque && !estado.terminales.length) alternarEnfoque(false);
}

async function compartirTerminal(id) {
  const url = `${location.origin}/ver/${id}`;
  try { await navigator.clipboard.writeText(url); avisar("Enlace copiado. Ábrelo donde quieras."); }
  catch (_) { avisar("Enlace: " + url); }
}

/* ─────────────────────────── equipos SSH ─────────────────────────── */
function destinoEquipo(m) {
  const destino = m.usuario ? `${m.usuario}@${m.host}` : m.host;
  return Number(m.puerto || 22) === 22 ? destino : `${destino}:${m.puerto}`;
}

async function cargarEquipos() {
  try {
    const datos = await api("/api/equipos");
    estado.equipos = datos.equipos || [];
  } catch (e) {
    avisar("No pude leer los equipos: " + e.message, "malo");
    estado.equipos = [];
  }
  pintarEquipos();
}

function pintarEquipos() {
  const lista = $("#lista-equipos");
  lista.innerHTML = estado.equipos.map(htmlEquipo).join("");
  $("#equipos-vacio").classList.toggle("oculto", estado.equipos.length > 0);
  actualizarKicker();
}

function htmlEquipo(m) {
  const clave = m.clave ? `<span class="equipo-clave">${escapar(String(m.clave).replace(/^\/home\/[^/]+/, "~"))}</span>` : "";
  return `
  <article class="equipo" data-id="${escapar(m.id)}">
    <div class="equipo-cab">
      <span class="equipo-nombre">${escapar(m.nombre || m.host)}</span>
      <span class="equipo-destino">${escapar(destinoEquipo(m))}</span>
      ${clave}
    </div>
    <div class="equipo-acciones">
      <button class="boton-primario" data-equipo="terminal" data-id="${escapar(m.id)}">Terminal</button>
      <button class="boton-suave" data-equipo="tmux" data-id="${escapar(m.id)}">Sesiones tmux</button>
      <span class="crece"></span>
      <button class="boton-suave" data-equipo="editar" data-id="${escapar(m.id)}">Editar</button>
      <button class="boton-suave" data-equipo="quitar" data-id="${escapar(m.id)}">Quitar</button>
    </div>
    <div class="equipo-tmux" data-tmux="${escapar(m.id)}"></div>
    <div class="equipo-tmux-crear">
      <input type="text" data-sesion-input="${escapar(m.id)}" placeholder="Sesión tmux nueva (${escapar(m.nombre || m.host)})" autocapitalize="off" spellcheck="false">
      <button class="boton-suave" data-equipo="nueva" data-id="${escapar(m.id)}">Abrir tmux</button>
    </div>
  </article>`;
}

async function abrirEquipo(id, sesion = "") {
  try {
    const datos = await api(`/api/equipos/${id}/abrir`, { cuerpo: { sesion } });
    const ficha = datos.terminal;
    estado.terminales = estado.terminales.filter((t) => t.id !== ficha.id);
    estado.terminales.push(ficha);
    crearPanel(ficha, true);
    activarTerminal(ficha.id);
    pintarPestanas();
    actualizarVacioTerminales();
    ir("terminales");
    avisar(sesion ? `Entrando en tmux · ${sesion}` : "Abriendo SSH…");
  } catch (e) {
    avisar(e.message, "malo");
  }
}

async function tmuxEquipo(id) {
  const caja = $(`[data-tmux="${id}"]`);
  if (!caja) return;
  caja.innerHTML = `<p class="equipo-aviso">Consultando sesiones tmux…</p>`;
  try {
    const datos = await api(`/api/equipos/${id}/tmux`, { cuerpo: {} });
    const sesiones = datos.sesiones || [];
    const aviso = datos.aviso ? `<p class="equipo-aviso">${escapar(datos.aviso)}</p>` : "";
    if (!sesiones.length) {
      caja.innerHTML = aviso || `<p class="equipo-aviso">Sin sesiones tmux abiertas. Escribe un nombre abajo para crear una.</p>`;
      return;
    }
    caja.innerHTML = sesiones.map((s) => `
      <div class="equipo-sesion">
        <i class="punto ${s.adjunta ? "viva" : ""}"></i>
        <span class="nombre">${escapar(s.nombre)}</span>
        <span class="meta">${s.ventanas} ventana${s.ventanas === 1 ? "" : "s"}${s.adjunta ? " · en uso" : ""}</span>
        <button class="boton-suave" data-equipo="abrir-sesion" data-id="${id}" data-sesion="${escapar(s.nombre)}">Enganchar</button>
      </div>`).join("");
  } catch (e) {
    caja.innerHTML = `<p class="equipo-aviso">${escapar(e.message)}</p>`;
  }
}

function nuevoEquipo() {
  const dialogo = $("#dialogo-equipo");
  const formulario = $("#form-equipo");
  formulario.reset();
  formulario.elements.id.value = "";
  formulario.elements.puerto.value = "22";
  $("#equipo-dialogo-titulo").textContent = "Nuevo equipo";
  $("#equipo-prueba-estado").classList.add("oculto");
  dialogo.showModal();
  setTimeout(() => formulario.elements.host.focus(), 50);
}

function editarEquipo(id) {
  const equipo = estado.equipos.find((m) => m.id === id);
  if (!equipo) return;
  const formulario = $("#form-equipo");
  formulario.reset();
  formulario.elements.id.value = equipo.id;
  formulario.elements.nombre.value = equipo.nombre || "";
  formulario.elements.host.value = equipo.host || "";
  formulario.elements.usuario.value = equipo.usuario || "";
  formulario.elements.puerto.value = equipo.puerto || 22;
  formulario.elements.clave.value = equipo.clave || "";
  $("#equipo-dialogo-titulo").textContent = "Editar equipo";
  $("#equipo-prueba-estado").classList.add("oculto");
  $("#dialogo-equipo").showModal();
}

async function probarEquipo() {
  const formulario = $("#form-equipo");
  const datos = new FormData(formulario);
  const estadoPrueba = $("#equipo-prueba-estado");
  estadoPrueba.className = "estado-prueba";
  estadoPrueba.textContent = "Probando… (usa tu agente SSH)";
  try {
    const respuesta = await api("/api/equipos/probar", { cuerpo: { maquina: Object.fromEntries(datos.entries()) } });
    estadoPrueba.textContent = respuesta.mensaje || (respuesta.bien ? "Conexión correcta." : "No pude conectar.");
    estadoPrueba.classList.add(respuesta.bien ? "bien" : "malo");
  } catch (e) {
    estadoPrueba.textContent = e.message;
    estadoPrueba.classList.add("malo");
  }
}

async function guardarEquipoDialogo(evento) {
  evento.preventDefault();
  const formulario = evento.target;
  const datos = Object.fromEntries(new FormData(formulario).entries());
  if (!String(datos.host || "").trim()) {
    formulario.elements.host.focus();
    return;
  }
  try {
    await api("/api/equipos", { cuerpo: datos });
    $("#dialogo-equipo").close();
    await cargarEquipos();
    avisar("Equipo guardado.");
  } catch (e) {
    avisar(e.message, "malo");
  }
}

async function importarEquipos() {
  try {
    const datos = await api("/api/equipos/importar", { cuerpo: {} });
    await cargarEquipos();
    avisar(datos.nuevos
      ? `Importados ${datos.nuevos} equipo${datos.nuevos === 1 ? "" : "s"} de ~/.ssh/config.`
      : "Ya estaban todos los equipos del SSH config.");
  } catch (e) {
    avisar(e.message, "malo");
  }
}

async function quitarEquipo(id) {
  const equipo = estado.equipos.find((m) => m.id === id);
  if (!equipo || !confirm(`¿Quitar «${equipo.nombre || equipo.host}» de Timón?`)) return;
  try {
    await api(`/api/equipos/${id}`, { metodo: "DELETE" });
    estado.equipos = estado.equipos.filter((m) => m.id !== id);
    pintarEquipos();
    avisar("Equipo quitado.");
  } catch (e) {
    avisar(e.message, "malo");
  }
}

function aplicarModo(modo) {
  estado.modo = modo;
  guardar("modo", modo);
  const efectivo = window.innerWidth <= 640 ? "separadas" : modo;
  const caja = $("#paneles");
  caja.classList.toggle("modo-juntas", efectivo === "juntas");
  caja.classList.toggle("modo-separadas", efectivo === "separadas");
  $$("#modo-layout button").forEach((b) => b.classList.toggle("activo", b.dataset.modo === modo));
  actualizarKicker();
  requestAnimationFrame(() => {
    ajustarTodo();
    setTimeout(ajustarTodo, 80);
  });
}

/* ─────────────────────────── OpenCode ─────────────────────────── */
async function cargarSesiones() {
  const caja = $("#lista-sesiones");
  caja.innerHTML = `<p class="tenue" style="padding:20px 4px">Leyendo el servidor de OpenCode…</p>`;
  try {
    const datos = await api("/api/opencode/sesiones");
    if (!datos.ok) throw new Error(datos.error || "OpenCode no responde.");
    estado.sesiones = datos.sesiones || [];
    pintarSesiones();
  } catch (e) {
    caja.innerHTML = `
      <div class="vacio">
        <div class="vacio-signo">✕</div>
        <h2>OpenCode no contesta</h2>
        <p>${escapar(e.message)} Comprueba que el servidor esté arriba y vuelve a intentarlo.</p>
        <div class="vacio-acciones"><button class="boton-suave" id="reintentar-sesiones">Reintentar</button></div>
      </div>`;
    const boton = $("#reintentar-sesiones");
    if (boton) boton.addEventListener("click", cargarSesiones);
  }
}

function pintarSesiones() {
  const caja = $("#lista-sesiones");
  const filtro = estado.busqueda.toLowerCase();
  const lista = estado.sesiones.filter((s) =>
    !filtro || s.titulo.toLowerCase().includes(filtro) || (s.carpeta || "").toLowerCase().includes(filtro));
  if (!lista.length) {
    caja.innerHTML = `<p class="tenue" style="padding:20px 4px">Ninguna sesión coincide.</p>`;
    return;
  }
  actualizarKicker();
  caja.innerHTML = lista.map((s, i) => `
    <article class="sesion" data-id="${s.id}">
      <div class="sesion-numero">${String(i + 1).padStart(2, "0")}</div>
      <div class="sesion-cuerpo">
        <h3 class="sesion-titulo">${escapar(s.titulo)}</h3>
        <div class="sesion-meta">
          <span class="carpeta">${escapar((s.carpeta || "").replace(/^\/home\/[^/]+/, "~"))}</span>
          <span>${escapar(relativo(s.actualizada))}</span>
          ${s.modelo ? `<span>${escapar(s.modelo)}</span>` : ""}
          ${s.ocupada ? `<span class="ocupada"><i></i>trabajando</span>` : ""}
        </div>
      </div>
      <div class="sesion-acciones">
        <button class="boton-suave" data-sesion="abrir">Abrir aquí</button>
        <button class="boton-suave" data-sesion="web">Web</button>
        <button class="boton-suave" data-sesion="copiar" title="Copiar el id"><svg><use href="#i-copiar"/></svg></button>
      </div>
    </article>`).join("");
}

async function alClicSesion(evento) {
  const boton = evento.target.closest("[data-sesion]");
  if (!boton) return;
  const tarjeta = boton.closest(".sesion");
  const sesion = estado.sesiones.find((s) => s.id === tarjeta.dataset.id);
  if (!sesion) return;
  const accion = boton.dataset.sesion;
  if (accion === "abrir") {
    try {
      const datos = await api("/api/opencode/abrir", {
        cuerpo: { id: sesion.id, carpeta: sesion.carpeta || "", titulo: sesion.titulo },
      });
      estado.terminales.push(datos.terminal);
      crearPanel(datos.terminal, true);
      activarTerminal(datos.terminal.id);
      pintarPestanas();
      actualizarVacioTerminales();
      ir("terminales");
    } catch (e) { avisar(e.message, "malo"); }
  } else if (accion === "web") {
    window.open(estado.opencodeUrl || `http://${location.hostname}:49374`, "_blank", "noopener");
  } else if (accion === "copiar") {
    try { await navigator.clipboard.writeText(sesion.id); avisar("Id copiado."); }
    catch (_) { avisar(sesion.id); }
  }
}

/* ─────────────────────────── IA local ─────────────────────────── */
async function cargarModelos() {
  const selector = $("#modelo-ia");
  try {
    const datos = await api("/api/ia/modelos");
    estado.modelos = datos.modelos || [];
    if (!datos.ok) throw new Error(datos.error);
    const preferido = leer("modelo", "");
    selector.innerHTML = estado.modelos.map((m) =>
      `<option value="${escapar(m.nombre)}">${escapar(m.nombre)} · ${escapar(m.parametros || m.familia)}</option>`).join("");
    if (preferido && estado.modelos.some((m) => m.nombre === preferido)) selector.value = preferido;
    $("#latido-ollama").className = "latido bien";
    $("#texto-ollama").textContent = `${estado.modelos.length} modelo${estado.modelos.length === 1 ? "" : "s"} local${estado.modelos.length === 1 ? "" : "es"}`;
    const donde = $("#ia-donde");
    if (donde) donde.textContent = `Ollama · ${estado.modelos.length} modelo${estado.modelos.length === 1 ? "" : "s"}`;
    actualizarKicker();
  } catch (e) {
    selector.innerHTML = `<option value="">Sin modelos</option>`;
    $("#latido-ollama").className = "latido mal";
    $("#texto-ollama").textContent = "sin respuesta";
    const donde = $("#ia-donde");
    if (donde) donde.textContent = "Ollama apagado";
  }
}

function pintarHilo() {
  const caja = $("#hilo-ia");
  if (!estado.hilo.length) {
    caja.innerHTML = `
      <div class="hilo-vacio" id="hilo-vacio">
        <div class="vacio-signo mono">&gt;_</div>
        <h2>Pregúntale lo que sea</h2>
        <p>Corre en tu equipo con Ollama. Si responde con viñetas, se convierte
          en tareas con un clic.</p>
        <div class="sugerencias">
          <button data-sugerencia="Hazme un plan de 4 pasos para ordenar la carpeta de descargas">Ordenar Descargas</button>
          <button data-sugerencia="Resume en cinco puntos qué tiene que tener una terminal bonita">Diseñar la terminal</button>
          <button data-sugerencia="Dame un plan de tres pasos para probar las terminales de Timón">Probar Timón</button>
        </div>
      </div>`;
    return;
  }
  caja.innerHTML = estado.hilo.map((m, i) => {
    const viñetas = m.rol === "ia" ? viñetasDe(m.texto) : [];
    const accion = viñetas.length >= 2 && !m.convertida
      ? `<div class="mensaje-acciones"><button class="boton-suave" data-tareas="${i}">Añadir ${viñetas.length} tareas</button></div>`
      : "";
    return `
    <div class="mensaje ${m.rol === "yo" ? "yo" : "ia"}">
      <div class="voz">${m.rol === "yo" ? "TÚ" : "IA"}</div>
      <div class="mensaje-cuerpo">${m.rol === "yo" ? escapar(m.texto).replace(/\n/g, "<br>") : formatear(m.texto)}${accion}</div>
    </div>`;
  }).join("");
  caja.scrollTop = caja.scrollHeight;
}

function viñetasDe(texto) {
  return String(texto || "").split("\n")
    .map((l) => l.match(/^\s*[-*•]\s+(.+)$/))
    .filter(Boolean).map((m) => m[1].trim()).filter(Boolean);
}

function formatear(texto) {
  const lineas = escapar(texto).split("\n");
  let html = "";
  let enLista = false;
  for (const linea of lineas) {
    const viñeta = linea.match(/^\s*[-*•]\s+(.+)$/);
    if (viñeta) {
      if (!enLista) { html += "<ul>"; enLista = true; }
      html += `<li>${negritas(viñeta[1])}</li>`;
      continue;
    }
    if (enLista) { html += "</ul>"; enLista = false; }
    if (!linea.trim()) continue;
    html += `<p>${negritas(linea)}</p>`;
  }
  if (enLista) html += "</ul>";
  return html;
}
const negritas = (t) => t
  .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
  .replace(/`([^`]+)`/g, "<code>$1</code>");

async function enviarIA() {
  if (estado.iaOcupada) return;
  const entrada = $("#entrada-ia");
  const texto = entrada.value.trim();
  if (!texto) return;
  const modelo = $("#modelo-ia").value;
  if (!modelo) { avisar("No hay modelos locales. Arranca Ollama y recarga.", "malo"); return; }
  entrada.value = "";
  entrada.style.height = "auto";
  estado.hilo.push({ rol: "yo", texto });
  const mensajeIA = { rol: "ia", texto: "" };
  estado.hilo.push(mensajeIA);
  pintarHilo();
  estado.iaOcupada = true;
  const burbuja = $$("#hilo-ia .mensaje.ia .mensaje-cuerpo").pop();
  if (burbuja) burbuja.classList.add("cursor-ia");

  try {
    const respuesta = await fetch("/api/ia/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mensaje: texto, modelo,
        historial: estado.hilo.slice(0, -2).slice(-12).map((m) => ({ rol: m.rol, texto: m.texto })),
      }),
    });
    if (!respuesta.ok) throw new Error("La IA local respondió " + respuesta.status);
    const lector = respuesta.body.getReader();
    const decodificador = new TextDecoder();
    let resto = "";
    while (true) {
      const { value, done } = await lector.read();
      if (done) break;
      resto += decodificador.decode(value, { stream: true });
      const partes = resto.split("\n\n");
      resto = partes.pop() || "";
      for (const parte of partes) {
        const linea = parte.split("\n").find((l) => l.startsWith("data: "));
        if (!linea) continue;
        let dato;
        try { dato = JSON.parse(linea.slice(6)); } catch (_) { continue; }
        if (dato.tipo === "trozo") {
          mensajeIA.texto += dato.d;
          if (burbuja) { burbuja.classList.remove("cursor-ia"); burbuja.innerHTML = formatear(mensajeIA.texto) + '<span class="cursor-ia"></span>'; }
          $("#hilo-ia").scrollTop = $("#hilo-ia").scrollHeight;
        } else if (dato.tipo === "error") {
          throw new Error(dato.mensaje);
        }
      }
    }
  } catch (e) {
    mensajeIA.texto = mensajeIA.texto || "";
    avisar(e.message, "malo");
    if (!mensajeIA.texto) estado.hilo = estado.hilo.filter((m) => m !== mensajeIA);
  } finally {
    estado.iaOcupada = false;
    guardar("hilo", estado.hilo.slice(-40));
    pintarHilo();
  }
}

async function añadirTareasDesde(indice) {
  const mensaje = estado.hilo[indice];
  if (!mensaje) return;
  const viñetas = viñetasDe(mensaje.texto);
  if (!viñetas.length) return;
  let añadidas = 0;
  for (const titulo of viñetas) {
    try {
      const datos = await api("/api/tareas", { cuerpo: { titulo, proyecto: "IA" } });
      estado.tareas.unshift(datos.tarea);
      añadidas++;
    } catch (_) {}
  }
  mensaje.convertida = true;
  guardar("hilo", estado.hilo.slice(-40));
  pintarHilo();
  await cargarTareas();
  if (añadidas) avisar(`${añadidas} tarea${añadidas === 1 ? "" : "s"} añadida${añadidas === 1 ? "" : "s"}.`);
}

/* ─────────────────────────── dictado ─────────────────────────── */
const dictado = {
  activo: false,
  motor: leer("motor", "google"),
  reconocimiento: null,
  grabadora: null,
  trozos: [],
  interino: "",
  texto: "",
  objetivo: null,
  ultimoFinal: 0,
  transcribiendo: false,
  inicio: 0,
  reloj: null,
};

function abrirDictado(objetivo) {
  const barra = $("#dictado");
  if (objetivo) dictado.objetivo = objetivo;
  barra.classList.remove("oculto");
  pintarDictado();
  if (dictado.motor === "google") iniciarGoogle();
  else iniciarLocal();
}

function cerrarDictado() {
  dictado.activo = false;
  clearInterval(dictado.reloj);
  if (dictado.reconocimiento) { try { dictado.reconocimiento.stop(); } catch (_) {} dictado.reconocimiento = null; }
  if (dictado.grabadora && dictado.grabadora.state !== "inactive") {
    try { dictado.grabadora.stop(); } catch (_) {}
  }
  $("#dictado").classList.add("oculto");
  $("#dictado").classList.remove("escuchando");
}

function capitalizar(texto) {
  if (!$("#dictado-corregir").checked) return texto;
  return capitalizarTexto(texto);
}

function relojDictado() {
  const segundos = Math.max(0, Math.floor((Date.now() - (dictado.inicio || Date.now())) / 1000));
  return `${String(Math.floor(segundos / 60)).padStart(2, "0")}:${String(segundos % 60).padStart(2, "0")}`;
}

function arrancarReloj() {
  dictado.inicio = Date.now();
  clearInterval(dictado.reloj);
  dictado.reloj = setInterval(() => {
    if (!dictado.activo) { clearInterval(dictado.reloj); return; }
    const vivo = $("#dictado-live");
    if (vivo) vivo.textContent = "Escuchando · " + relojDictado();
  }, 500);
}

function textoDictado() {
  return capitalizar((dictado.texto + (dictado.interino ? " " + dictado.interino : "")).trim());
}

function pintarDictado() {
  const texto = $("#dictado-texto");
  const final = dictado.texto;
  const interino = dictado.interino;
  texto.innerHTML = final || interino
    ? `${escapar(final)}${interino ? ` <span class="interino">${escapar(interino)}</span>` : ""}`
    : `<span class="tenue">${dictado.transcribiendo ? "Transcribiendo…" : "Habla y verás el texto aquí…"}</span>`;
  $("#dictado").classList.toggle("escuchando", dictado.activo);
  const vivo = $("#dictado-live");
  if (vivo) {
    if (dictado.transcribiendo) vivo.textContent = "Transcribiendo…";
    else if (dictado.activo) vivo.textContent = "Escuchando · " + relojDictado();
    else vivo.textContent = "";
  }
  $$("#motor-voz button").forEach((b) => b.classList.toggle("activo", b.dataset.motor === dictado.motor));
  $("#dictado-insertar").textContent = dictado.motor === "local" && dictado.activo ? "Detener y transcribir" : "Insertar";
  $("#dictado-insertar").classList.toggle("boton-primario", dictado.motor === "local" && dictado.activo);
  $("#dictado-insertar").classList.toggle("boton-suave", !(dictado.motor === "local" && dictado.activo));
}

const datosVoz = { local: false, modelo: "" };

function corregir(texto) {
  if (!$("#dictado-corregir").checked) return String(texto).trim();
  return corregirTexto(texto);
}

function pegarTrozo(trozo, esFinal) {
  let limpio = corregir(trozo);
  if (!limpio) return;
  const puntuar = $("#dictado-puntuacion").checked;
  let separador = "";
  if (dictado.texto) {
    const ultimo = dictado.texto.trimEnd();
    if (puntuar && !/[.,;:!?…]$/.test(ultimo)) {
      const pausa = Date.now() - (dictado.ultimoFinal || 0);
      separador = pausa > 2400 ? ". " : pausa > 750 ? ", " : " ";
    } else if (!/\s$/.test(dictado.texto)) {
      separador = " ";
    }
  }
  dictado.texto = (dictado.texto + separador + limpio).replace(/\s+([,.;:!?])/g, "$1");
  if (esFinal) dictado.ultimoFinal = Date.now();
  pintarDictado();
}

function iniciarGoogle() {
  const Motor = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Motor) {
    avisar("Este navegador no trae dictado. Usa el motor local.", "malo");
    cambiarMotor("local");
    return;
  }
  if (dictado.reconocimiento) { try { dictado.reconocimiento.stop(); } catch (_) {} }
  const r = new Motor();
  r.lang = "es-VE";
  r.continuous = true;
  r.interimResults = true;
  r.maxAlternatives = 1;
  dictado.reconocimiento = r;
  dictado.activo = true;
  arrancarReloj();
  pintarDictado();

  r.onresult = (evento) => {
    let interino = "";
    for (let i = evento.resultIndex; i < evento.results.length; i++) {
      const resultado = evento.results[i];
      const texto = resultado[0].transcript;
      if (resultado.isFinal) {
        pegarTrozo(texto, true);
      } else {
        interino += texto;
      }
    }
    dictado.interino = interino.trim();
    pintarDictado();
  };
  r.onerror = (evento) => {
    if (evento.error === "no-speech") return;
    if (evento.error === "language-not-supported") {
      avisar("es-VE no está disponible; pruebo con es-ES.");
      r.lang = "es-ES";
      return;
    }
    if (evento.error === "network") {
      dictado.activo = false;
      pintarDictado();
      avisar("El dictado del navegador necesita internet. Cambia a Local.", "malo");
      return;
    }
    if (evento.error === "not-allowed") {
      avisar("El navegador no dio permiso al micrófono.", "malo");
      cerrarDictado();
    }
  };
  r.onend = () => {
    if (dictado.activo && dictado.motor === "google") {
      setTimeout(() => { if (dictado.activo && dictado.motor === "google") { try { r.start(); } catch (_) {} } }, 220);
    }
  };
  try { r.start(); } catch (_) { setTimeout(() => { try { r.start(); } catch (_) {} }, 300); }
}

async function iniciarLocal() {
  if (!datosVoz.local) {
    avisar("El dictado local necesita whisper-ctranslate2 instalado.", "malo");
    return;
  }
  if (dictado.activo) { detenerLocal(); return; }
  try {
    const arroyo = await navigator.mediaDevices.getUserMedia({ audio: true });
    const grabadora = new MediaRecorder(arroyo, { mimeType: MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm" });
    const trozos = [];
    grabadora.ondataavailable = (e) => { if (e.data.size) trozos.push(e.data); };
    grabadora.onstop = async () => {
      arroyo.getTracks().forEach((t) => t.stop());
      const blob = new Blob(trozos, { type: "audio/webm" });
      dictado.activo = false;
      dictado.transcribiendo = true;
      pintarDictado();
      try {
        const respuesta = await fetch("/api/voz", { method: "POST", body: blob, headers: { "Content-Type": "audio/webm" } });
        const datos = await respuesta.json();
        if (!respuesta.ok || datos.ok === false) throw new Error(datos.error || "No pude transcribir.");
        if (datos.texto) {
          const puntuar = $("#dictado-puntuacion").checked;
          const texto = corregir(datos.texto);
          dictado.texto = (dictado.texto ? dictado.texto + " " : "") + texto + (puntuar && !/[.!?…]$/.test(texto) ? "." : "");
        } else {
          avisar("No se entendió nada en la grabación.", "malo");
        }
      } catch (e) { avisar(e.message, "malo"); }
      dictado.transcribiendo = false;
      pintarDictado();
    };
    grabadora.start();
    dictado.grabadora = grabadora;
    dictado.activo = true;
    dictado.interino = "Grabando… pulsa Detener cuando termines.";
    arrancarReloj();
    pintarDictado();
  } catch (e) {
    avisar("No pude abrir el micrófono: " + e.message, "malo");
  }
}

function detenerLocal() {
  if (dictado.grabadora && dictado.grabadora.state !== "inactive") {
    dictado.interino = "";
    dictado.grabadora.stop();
  }
}

function cambiarMotor(motor) {
  dictado.motor = motor;
  guardar("motor", motor);
  if (dictado.activo) {
    if (dictado.reconocimiento) { try { dictado.reconocimiento.stop(); } catch (_) {} dictado.reconocimiento = null; }
    if (dictado.grabadora && dictado.grabadora.state !== "inactive") { dictado.activo = false; dictado.grabadora.stop(); }
    dictado.activo = false;
    setTimeout(() => { if (motor === "google") iniciarGoogle(); else iniciarLocal(); }, 260);
  }
  pintarDictado();
}

function insertarDictado() {
  const texto = textoDictado();
  if (!texto) { avisar("Todavía no hay texto.", "malo"); return; }
  const objetivo = dictado.objetivo;
  if (objetivo && document.contains(objetivo)) {
    const inicio = objetivo.selectionStart ?? objetivo.value.length;
    const fin = objetivo.selectionEnd ?? objetivo.value.length;
    objetivo.value = objetivo.value.slice(0, inicio) + texto + objetivo.value.slice(fin);
    objetivo.dispatchEvent(new Event("input", { bubbles: true }));
    objetivo.focus();
    const pos = inicio + texto.length;
    objetivo.setSelectionRange(pos, pos);
    avisar("Insertado.");
  } else {
    avisar("Elige un campo de texto y vuelve a pulsar Insertar.", "malo");
  }
}

async function copiarDictado() {
  const texto = textoDictado();
  if (!texto) { avisar("Todavía no hay texto.", "malo"); return; }
  try { await navigator.clipboard.writeText(texto); avisar("Copiado al portapapeles."); }
  catch (_) { avisar("No pude copiar automáticamente.", "malo"); }
}

/* ─────────────────────────── arranque ─────────────────────────── */
async function cargarEstado() {
  try {
    const datos = await api("/api/estado");
    datosVoz.local = !!datos.voz?.local;
    datosVoz.modelo = datos.voz?.modelo || "";
    if (datos.ollama?.ok) {
      estado.modelos = datos.ollama.modelos || [];
      $("#latido-ollama").className = "latido bien";
      $("#texto-ollama").textContent = `${estado.modelos.length} modelo${estado.modelos.length === 1 ? "" : "s"}`;
    } else {
      $("#latido-ollama").className = "latido mal";
      $("#texto-ollama").textContent = "detenido";
    }
    estado.opencodeUrl = datos.opencode_url || `http://${location.hostname}:49374`;
    $("#latido-opencode").className = "latido " + (datos.opencode?.ok ? "bien" : "mal");
    $("#texto-opencode").textContent = datos.opencode?.ok
      ? "servidor listo"
      : (datos.opencode?.error || "sin respuesta");
  } catch (e) {
    $("#latido-ollama").className = "latido mal";
    avisar("El servidor de Timón no responde.", "malo");
  }
}

function conectarEventos() {
  $$(".menu-item").forEach((b) => b.addEventListener("click", () => ir(b.dataset.ir)));
  $$(".filtro").forEach((b) => b.addEventListener("click", () => {
    estado.filtro = b.dataset.filtro;
    guardar("filtro", estado.filtro);
    $$(".filtro").forEach((x) => x.classList.toggle("activo", x === b));
    pintarTareas();
  }));

  document.addEventListener("click", (e) => {
    const cerrar = e.target.closest("[data-cerrar-dialogo]");
    if (cerrar) cerrar.closest("dialog")?.close();
  });
  $("#form-tarea-editar").addEventListener("submit", guardarDialogoTarea);
  $("#btn-detalles").addEventListener("click", () => abrirDialogoTarea(null));

  $("#form-tarea").addEventListener("submit", (e) => {
    e.preventDefault();
    const entrada = $("#entrada-tarea");
    crearTarea(entrada.value);
    entrada.value = "";
    entrada.focus();
  });

  $("#lista-tareas").addEventListener("click", alClicTarea);
  $("#vacio-crear").addEventListener("click", () => {
    $("#entrada-tarea").focus();
    $("#entrada-tarea").scrollIntoView({ block: "center", behavior: "smooth" });
  });

  document.addEventListener("click", (e) => {
    const boton = e.target.closest("[data-mic]");
    if (!boton) return;
    e.preventDefault();
    const formulario = boton.closest("form");
    let objetivo = formulario ? $("input, textarea", formulario) : null;
    if (!objetivo && document.activeElement?.matches("input, textarea")) objetivo = document.activeElement;
    if (!objetivo && estado.vista === "tareas") objetivo = $("#entrada-tarea");
    if (!objetivo && estado.vista === "ia") objetivo = $("#entrada-ia");
    abrirDictado(objetivo);
  });

  $("#btn-nueva").addEventListener("click", () => {
    const dialogo = $("#dialogo-terminal");
    $("#form-terminal").reset();
    dialogo.showModal();
    setTimeout(() => $("#form-terminal input[name=titulo]").focus(), 40);
  });

  $("#form-terminal").addEventListener("submit", (e) => {
    const submitter = e.submitter;
    if (submitter && submitter.value === "cancelar") return;
    e.preventDefault();
    const datos = new FormData(e.target);
    const comando = String(datos.get("comando") || "").trim();
    const dialogo = $("#dialogo-terminal");
    dialogo.close();
    abrirTerminal({
      titulo: String(datos.get("titulo") || "").trim() || (comando ? comando.split(" ")[0] : "Shell"),
      cwd: String(datos.get("cwd") || "").trim(),
      argv: comando ? comando.split(/\s+/) : null,
    });
  });

  $("#vacio-shell").addEventListener("click", () => abrirTerminal({ titulo: "Shell", origen: "shell" }));
  $("#vacio-opencode").addEventListener("click", () => abrirTerminal({ titulo: "OpenCode", argv: ["opencode"], origen: "opencode" }));

  $("#equipo-nuevo").addEventListener("click", nuevoEquipo);
  $("#vacio-equipo-nuevo").addEventListener("click", nuevoEquipo);
  $("#equipos-importar").addEventListener("click", importarEquipos);
  $("#equipos-refrescar").addEventListener("click", cargarEquipos);
  $("#form-equipo").addEventListener("submit", guardarEquipoDialogo);
  $("#probar-equipo").addEventListener("click", probarEquipo);
  $("#lista-equipos").addEventListener("click", (e) => {
    const boton = e.target.closest("[data-equipo]");
    if (!boton) return;
    const id = boton.dataset.id;
    const accion = boton.dataset.equipo;
    if (accion === "terminal") abrirEquipo(id);
    else if (accion === "tmux") tmuxEquipo(id);
    else if (accion === "editar") editarEquipo(id);
    else if (accion === "quitar") quitarEquipo(id);
    else if (accion === "abrir-sesion") abrirEquipo(id, boton.dataset.sesion || "");
    else if (accion === "nueva") {
      const entrada = $(`[data-sesion-input="${id}"]`);
      abrirEquipo(id, entrada?.value || "");
    }
  });
  $("#lista-equipos").addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const entrada = e.target.closest("[data-sesion-input]");
    if (!entrada) return;
    e.preventDefault();
    abrirEquipo(entrada.dataset.sesionInput, entrada.value || "");
  });

  $("#cerrar-instalar").addEventListener("click", () => {
    $("#instalar-ios").classList.add("oculto");
    guardar("instalar-ios-oculto", true);
  });

  $("#pestanas").addEventListener("click", (e) => {
    const cerrar = e.target.closest("[data-cerrar]");
    if (cerrar) { cerrarTerminal(cerrar.dataset.cerrar); return; }
    const pestana = e.target.closest(".pestana");
    if (pestana) activarTerminal(pestana.dataset.id);
  });

  $$("#modo-layout button").forEach((b) => b.addEventListener("click", () => aplicarModo(b.dataset.modo)));
  $("#btn-compartir").addEventListener("click", () => estado.activa ? compartirTerminal(estado.activa) : avisar("Abre una terminal primero.", "malo"));
  $("#btn-enfoque").addEventListener("click", () => alternarEnfoque());
  $("#salir-enfoque").addEventListener("click", () => alternarEnfoque(false));

  $("#refrescar-sesiones").addEventListener("click", cargarSesiones);
  $("#nueva-sesion").addEventListener("click", () => abrirTerminal({ titulo: "OpenCode", argv: ["opencode"], origen: "opencode" }));
  $("#buscar-sesion").addEventListener("input", (e) => { estado.busqueda = e.target.value; pintarSesiones(); });
  $("#lista-sesiones").addEventListener("click", alClicSesion);

  $("#form-ia").addEventListener("submit", (e) => { e.preventDefault(); enviarIA(); });
  $("#entrada-ia").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); enviarIA(); }
  });
  $("#entrada-ia").addEventListener("input", (e) => {
    e.target.style.height = "auto";
    e.target.style.height = Math.min(150, e.target.scrollHeight) + "px";
  });
  $("#modelo-ia").addEventListener("change", (e) => guardar("modelo", e.target.value));
  $("#limpiar-ia").addEventListener("click", () => {
    estado.hilo = [];
    guardar("hilo", []);
    pintarHilo();
  });
  $("#hilo-ia").addEventListener("click", (e) => {
    const sugerencia = e.target.closest("[data-sugerencia]");
    if (sugerencia) { $("#entrada-ia").value = sugerencia.dataset.sugerencia; enviarIA(); return; }
    const convertir = e.target.closest("[data-tareas]");
    if (convertir) añadirTareasDesde(Number(convertir.dataset.tareas));
  });

  $$("#motor-voz button").forEach((b) => b.addEventListener("click", () => cambiarMotor(b.dataset.motor)));
  $("#dictado-copiar").addEventListener("click", copiarDictado);
  $("#dictado-insertar").addEventListener("click", () => {
    if (dictado.motor === "local" && dictado.activo) detenerLocal();
    else insertarDictado();
  });
  $("#dictado-cerrar").addEventListener("click", () => {
    if (dictado.motor === "local" && dictado.activo) {
      detenerLocal();
      setTimeout(cerrarDictado, 60);
    } else cerrarDictado();
  });
  $("#dictado-puntuacion").addEventListener("change", (e) => guardar("puntuacion", e.target.checked));
  $("#dictado-corregir").addEventListener("change", (e) => guardar("corregir", e.target.checked));

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("#dictado").classList.contains("oculto")) {
      if (dictado.motor === "local" && dictado.activo) detenerLocal();
      cerrarDictado();
    }
    if (e.altKey && !e.ctrlKey && !e.metaKey) {
      const mapa = { "1": "tareas", "2": "terminales", "3": "opencode", "4": "equipos", "5": "ia" };
      if (mapa[e.key]) { e.preventDefault(); ir(mapa[e.key]); }
    }
    if (e.ctrlKey && e.shiftKey && (e.key === "f" || e.key === "F")) {
      e.preventDefault();
      if (estado.vista !== "terminales" && estado.terminales.length) ir("terminales");
      alternarEnfoque();
    }
    if (e.ctrlKey && e.shiftKey && (e.key === "t" || e.key === "T")) {
      e.preventDefault();
      abrirTerminal({ titulo: "Shell" });
    }
    if (e.ctrlKey && e.shiftKey && (e.key === "d" || e.key === "D")) {
      e.preventDefault();
      let objetivo = document.activeElement?.matches("input, textarea") ? document.activeElement : null;
      if (!objetivo && estado.vista === "tareas") objetivo = $("#entrada-tarea");
      if (!objetivo && estado.vista === "ia") objetivo = $("#entrada-ia");
      abrirDictado(objetivo);
    }
  });

  let temporizadorAncho = null;
  window.addEventListener("resize", () => {
    clearTimeout(temporizadorAncho);
    temporizadorAncho = setTimeout(() => {
      if (estado.vista === "terminales") { aplicarModo(estado.modo); ajustarTodo(); }
    }, 160);
  });
}

async function iniciar() {
  const puntuacion = leer("puntuacion", true);
  const corregirPref = leer("corregir", true);
  const motor = leer("motor", "google");
  $("#dictado-puntuacion").checked = puntuacion;
  $("#dictado-corregir").checked = corregirPref;
  dictado.motor = motor;

  $$(".filtro").forEach((b) => b.classList.toggle("activo", b.dataset.filtro === estado.filtro));
  aplicarModo(estado.modo);
  conectarEventos();
  iniciarTeclasMovil();
  mostrarInstalarIOS();
  pintarAccionesCabecera();
  ir("tareas");
  conectarGlobal();
  await Promise.all([cargarTareas(), cargarEstado(), cargarTerminales()]);
  pintarDictado();
  cargarModelos();
  setInterval(cargarEstado, 60000);

  const params = new URLSearchParams(location.search);
  const vista = params.get("vista");
  if (["terminales", "equipos", "opencode", "ia"].includes(vista)) ir(vista);
  if (params.get("enfoque") === "1") {
    if (!estado.terminales.length) await abrirTerminal({ titulo: "Shell" });
    alternarEnfoque(true);
    history.replaceState(null, "", location.pathname);
  }
}

document.addEventListener("DOMContentLoaded", iniciar);
