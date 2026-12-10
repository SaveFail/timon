"use strict";

const id = location.pathname.split("/").filter(Boolean).pop();
const marco = document.getElementById("marco");
const aviso = document.getElementById("aviso");

const terminal = new Terminal({
  fontFamily: '"JetBrains Mono", monospace',
  fontSize: 13,
  lineHeight: 1.28,
  cursorBlink: false,
  disableStdin: true,
  scrollback: 6000,
  theme: {
    background: "#17110e", foreground: "#e8ddc9", cursor: "#c19a5b",
    selectionBackground: "rgba(193,154,91,.3)",
    black: "#1d1612", red: "#cf7a63", green: "#a2c28b", yellow: "#d9b77c",
    blue: "#93aec9", magenta: "#c99fba", cyan: "#93c5bf", white: "#e8ddc9",
    brightBlack: "#766250", brightRed: "#e5907a", brightGreen: "#bcd9a5",
    brightYellow: "#ecd3a4", brightBlue: "#aec9e2", brightMagenta: "#ddb7d0",
    brightCyan: "#aedcd6", brightWhite: "#fff7ea",
  },
});
const ajuste = new FitAddon.FitAddon();
terminal.loadAddon(ajuste);
terminal.open(marco);
ajuste.fit();

const flujo = new EventSource(`/api/terminales/${id}/flujo`);
flujo.onmessage = (mensaje) => {
  let dato;
  try { dato = JSON.parse(mensaje.data); } catch (_) { return; }
  if (dato.tipo === "listo") {
    terminal.reset();
    if (dato.historial) terminal.write(dato.historial);
    ajuste.fit();
    if (!dato.viva) {
      aviso.textContent = "Esta terminal ya había terminado.";
      aviso.style.display = "block";
    }
  } else if (dato.tipo === "salida") {
    terminal.write(dato.d);
  } else if (dato.tipo === "fin") {
    aviso.textContent = "La terminal ha terminado.";
    aviso.style.display = "block";
    flujo.close();
  }
};

fetch("/api/terminales").then((r) => r.json()).then((datos) => {
  const ficha = (datos.terminales || []).find((t) => t.id === id);
  if (!ficha) return;
  document.getElementById("titulo").textContent = ficha.titulo;
  document.getElementById("cwd").textContent = ficha.cwd;
  document.title = ficha.titulo + " · Timón";
}).catch(() => {});

window.addEventListener("resize", () => ajuste.fit());
