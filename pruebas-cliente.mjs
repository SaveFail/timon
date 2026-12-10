/* Pruebas de la corrección del dictado.  node pruebas-cliente.mjs */
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { corregirTexto, capitalizarTexto } = require("./public/texto.js");

const casos = [
  ["Cuesta 1.99 dolares", "Cuesta 1.99 dolares"],
  ["11.709,88 Bs", "11.709,88 Bs"],
  ["escribe a carlos@timon.com", "escribe a carlos@timon.com"],
  ["mira timon.com", "mira timon.com"],
  ["abre timon y opencode", "abre Timón y OpenCode"],
  ["hola,que tal", "hola, que tal"],
  ["cuesta 1,99 euros", "cuesta 1,99 euros"],
  ["  dos   espacios  ", "dos espacios"],
  ["kathenix lo hace", "Kathenix lo hace"],
];

let fallos = 0;
for (const [entrada, esperado] of casos) {
  const obtenido = corregirTexto(entrada);
  const bien = obtenido === esperado;
  if (!bien) fallos++;
  console.log(`${bien ? "  ok  " : "  FALLA"} ${JSON.stringify(entrada)} → ${JSON.stringify(obtenido)}`);
  if (!bien) console.log(`         esperado ${JSON.stringify(esperado)}`);
}

const capital = [
  ["hola. adiós", "Hola. Adiós"],
  ["ya está", "Ya está"],
];
for (const [entrada, esperado] of capital) {
  const obtenido = capitalizarTexto(entrada);
  const bien = obtenido === esperado;
  if (!bien) fallos++;
  console.log(`${bien ? "  ok  " : "  FALLA"} capitalizar ${JSON.stringify(entrada)} → ${JSON.stringify(obtenido)}`);
}

console.log(`\n  ${casos.length + capital.length - fallos} pasan · ${fallos} fallan`);
process.exit(fallos ? 1 : 0);
