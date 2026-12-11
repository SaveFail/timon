"use strict";

const params = new URLSearchParams(location.search);
const url = params.get("url") || `${location.origin}/`;
const caja = document.getElementById("qr");
const texto = document.getElementById("url");
texto.textContent = url;

function pintarQR() {
  caja.innerHTML = "";
  try {
    new QRCode(caja, {
      text: url,
      width: 260,
      height: 260,
      colorDark: "#2c1b14",
      colorLight: "#ffffff",
      correctLevel: QRCode.CorrectLevel.M,
    });
  } catch (error) {
    caja.innerHTML = `<span class="fallo">No pude dibujar el QR.<br>Abre la dirección de abajo en Safari.</span>`;
  }
}

if (typeof QRCode === "function") {
  pintarQR();
} else {
  caja.innerHTML = `<span class="fallo">No pude cargar el generador de QR.<br>Abre la dirección de abajo en Safari.</span>`;
}

document.getElementById("copiar").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(url);
    document.getElementById("copiar").textContent = "Copiado";
  } catch (_) {
    texto.focus();
  }
});

document.getElementById("cerrar").addEventListener("click", () => window.close());
