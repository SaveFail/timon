/* Corrección del dictado. Se separa del resto del cliente para poder probarla
   sin navegador (ver pruebas-cliente.mjs). */
"use strict";

function corregirTexto(texto, opciones = {}) {
  let s = String(texto ?? "").trim();
  if (opciones.marcas !== false) {
    const cambios = [
      [/(?<![\w@.-])open ?code(?![\w@.-])/gi, "OpenCode"],
      [/(?<![\w@.-])kathenix(?![\w@.-])/gi, "Kathenix"],
      [/(?<![\w@.-])tim[oó]n(?![\w@.-])/gi, "Timón"],
      [/(?<![\w@.-])whatsapp(?![\w@.-])/gi, "WhatsApp"],
      [/(?<![\w@.-])chat ?gpt(?![\w@.-])/gi, "ChatGPT"],
      [/(?<![\w@.-])open ?ai(?![\w@.-])/gi, "OpenAI"],
    ];
    for (const [patron, valor] of cambios) s = s.replace(patron, valor);
  }
  s = s
    .replace(/\s+([,.;:!?])/g, "$1")
    .replace(/([,;:!?])(?=[^\s\d.,;:!?…])/g, "$1 ")
    .replace(/\s{2,}/g, " ");
  return s;
}

function capitalizarTexto(texto) {
  return String(texto ?? "")
    .replace(/^([a-záéíóúüñ])/, (c) => c.toUpperCase())
    .replace(/([.!?…]\s+)([a-záéíóúüñ])/g, (m, a, b) => a + b.toUpperCase());
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { corregirTexto, capitalizarTexto };
}
