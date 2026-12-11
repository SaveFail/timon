#!/usr/bin/env python3
"""Timón · aplicación de escritorio nativa (GTK3 + VTE).

Sin navegador y sin Electron: terminales reales con VTE, tareas que comparten
el mismo data/tareas.json, sesiones de OpenCode y chat con Ollama local.

    timon            abre la cabina
    timon terminal   abre en terminal a pantalla completa
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.request
import uuid
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Vte", "2.91")

from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte  # noqa: E402

RAIZ = Path(__file__).resolve().parent
PUBLICO = RAIZ / "public"
DATOS = Path(os.environ.get("TIMON_DATOS", RAIZ / "data"))
TAREAS = DATOS / "tareas.json"
CASA = Path.home()
OLLAMA = os.environ.get("TIMON_OLLAMA", "http://127.0.0.1:11434").rstrip("/")
OPENCODE = os.environ.get("TIMON_OPENCODE", "http://127.0.0.1:49374").rstrip("/")
OPENCODE_CONFIG = CASA / ".config/opencode/service.json"
OPENCODE_DB = CASA / ".local/share/opencode/opencode.db"
OPENCODE_BIN = CASA / ".opencode/bin/opencode"
WHISPER = Path(os.environ.get(
    "TIMON_WHISPER", str(CASA / ".local/bin/whisper-ctranslate2")))
WHISPER_MODELO = os.environ.get("TIMON_WHISPER_MODELO", "small")

SISTEMA_IA = (
    "Eres la IA local de Timón, una cabina de trabajo en el escritorio. "
    "Respondes en español, breve y concreto, sin relleno. Cuando te pidan un plan, "
    "devuelve solo una lista de pasos, una por línea, empezando por '- '."
)

SISTEMA_TAREAS = (
    "Eres Timón, un agente local en el escritorio Linux del usuario. "
    "Puedes crear o modificar archivos y ejecutar comandos, pero el usuario debe confirmar cada acción. "
    "Cuando el usuario te pida hacer algo, responde con una sola acción en un bloque exacto:\n"
    "```accion\n"
    "{\"tipo\":\"comando\",\"cwd\":\"/home/save\",\"comando\":\"ls -la\",\"explicacion\":\"qué hace\"}\n"
    "```\n"
    "o\n"
    "```accion\n"
    "{\"tipo\":\"archivo\",\"ruta\":\"/home/save/ejemplo.txt\",\"contenido\":\"texto completo\",\"explicacion\":\"qué crea\"}\n"
    "```\n"
    "Usa rutas absolutas, una acción por respuesta y no digas que la ejecutaste: el usuario pulsa Ejecutar. "
    "Para conversación normal, responde sin bloque. Si falta información, pregunta antes de proponer la acción."
)

CONFIG = DATOS / "config.json"
CFG_DEFECTO = {
    "fondo": "#1d1815", "superficie": "#27201b", "borde": "#3b2e25",
    "texto": "#f2e9db", "tenue": "#ab9986", "acento": "#d3ad72",
    "vino": "#4a0b0e", "boton": "#2e2620",
    "terminal_fondo": "#171310", "terminal_texto": "#e9dfcf",
    "fuente_ui": "Poppins", "tam_ui": 14,
    "fuente_term": "JetBrains Mono", "tam_term": 12,
    "densidad": "normal", "sidebar": 230, "sidebar_visible": True,
    "sidebar_lado": "izquierda",
    "notif_movida": False, "notif_x": 14, "notif_y": 14, "recordatorio_min": 5,
    "modelo_ia": "", "modo_tareas": True,
    "dividida": False, "dividida_vertical": False,
    "imagen_rail": "", "paleta": "timon",
}

PRESETS = {
    "timon": {clave: CFG_DEFECTO[clave] for clave in (
        "fondo", "superficie", "borde", "texto", "tenue", "acento", "vino",
        "boton", "terminal_fondo", "terminal_texto", "paleta")},
    "noche": {"fondo": "#0f1115", "superficie": "#171a21", "borde": "#2a3140",
              "texto": "#e6e9ef", "tenue": "#8a93a5", "acento": "#7aa2f7",
              "vino": "#1f2a44", "boton": "#1c212b", "terminal_fondo": "#0b0e14",
              "terminal_texto": "#d7dce6", "paleta": "solar"},
    "papel": {"fondo": "#f4eee3", "superficie": "#fffdf8", "borde": "#d8cbb6",
              "texto": "#241a16", "tenue": "#756657", "acento": "#8a6a3a",
              "vino": "#500000", "boton": "#ece3d3", "terminal_fondo": "#fffdf8",
              "terminal_texto": "#241a16", "paleta": "claro"},
    "contraste": {"fondo": "#000000", "superficie": "#111111", "borde": "#444444",
                  "texto": "#ffffff", "tenue": "#c9c9c9", "acento": "#ffd479",
                  "vino": "#5a0000", "boton": "#1a1a1a", "terminal_fondo": "#000000",
                  "terminal_texto": "#ffffff", "paleta": "timon"},
}

PALETAS = {
    "timon": ["#1d1612", "#cf7a63", "#a2c28b", "#d9b77c", "#93aec9", "#c99fba", "#93c5bf", "#e8ddc9",
              "#766250", "#e5907a", "#bcd9a5", "#ecd3a4", "#aec9e2", "#ddb7d0", "#aedcd6", "#fff7ea"],
    "gruvbox": ["#282828", "#cc241d", "#98971a", "#d79921", "#458588", "#b16286", "#689d6a", "#ebdbb2",
                "#928374", "#fb4934", "#b8bb26", "#fabd2f", "#83a598", "#d3869b", "#8ec07c", "#fbf1c7"],
    "solar": ["#073642", "#dc322f", "#859900", "#b58900", "#268bd2", "#d33682", "#2aa198", "#eee8d5",
              "#586e75", "#cb4b16", "#586e75", "#657b83", "#839496", "#6c71c4", "#93a1a1", "#fdf6e3"],
    "claro": ["#2b2823", "#b3261e", "#3f6b2f", "#8a6d1a", "#2f5f8a", "#7a3f74", "#2f6f6a", "#f4eee3",
              "#6f6255", "#c0483f", "#557a3f", "#a88a3a", "#4a7aa8", "#9a5a92", "#4a8a84", "#fffdf8"],
}

COLORES_TERMINAL = PALETAS["timon"]


def cargar_config() -> dict:
    cfg = dict(CFG_DEFECTO)
    try:
        guardado = json.loads(CONFIG.read_text("utf-8"))
        if isinstance(guardado, dict):
            cfg.update({k: v for k, v in guardado.items() if k in CFG_DEFECTO})
    except Exception:
        pass
    return cfg


def guardar_config(cfg: dict) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    temporal = CONFIG.with_suffix(".tmp")
    temporal.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf-8")
    os.replace(temporal, CONFIG)


DECISIONES = DATOS / "decisiones.json"


def cargar_todas_decisiones() -> list[dict]:
    try:
        datos = json.loads(DECISIONES.read_text("utf-8"))
        if isinstance(datos, list):
            return [d for d in datos if isinstance(d, dict)]
    except Exception:
        pass
    return []


def cargar_decisiones() -> list[dict]:
    return [d for d in cargar_todas_decisiones()
            if not d.get("respuesta") and not d.get("atendida")]


def guardar_decisiones(decisiones: list[dict]) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    temporal = DECISIONES.with_suffix(".tmp")
    temporal.write_text(json.dumps(decisiones, ensure_ascii=False, indent=1), "utf-8")
    os.replace(temporal, DECISIONES)


def ahora() -> float:
    return time.time()


# ─────────────────────────── equipos (SSH) ───────────────────────────

MAQUINAS = DATOS / "maquinas.json"
SSH_CONFIG = CASA / ".ssh/config"


def leer_maquinas() -> list[dict]:
    """Equipos guardados por el usuario (data/maquinas.json)."""
    try:
        datos = json.loads(MAQUINAS.read_text("utf-8"))
        if isinstance(datos, list):
            equipos = []
            for crudo in datos:
                if not isinstance(crudo, dict) or not crudo.get("host"):
                    continue
                try:
                    equipos.append(normalizar_maquina(crudo))
                except ValueError:
                    continue
            return equipos
    except Exception:
        pass
    return []


def guardar_maquinas(maquinas: list[dict]) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    temporal = MAQUINAS.with_suffix(".tmp")
    temporal.write_text(json.dumps(maquinas, ensure_ascii=False, indent=1), "utf-8")
    os.replace(temporal, MAQUINAS)


def normalizar_maquina(datos: dict, base: dict | None = None) -> dict:
    m = dict(base or {})
    host = str(datos.get("host", m.get("host", "")) or "").strip()
    if not host:
        raise ValueError("El equipo necesita un host o una IP.")
    nombre = str(datos.get("nombre", m.get("nombre", "")) or "").strip()
    m["nombre"] = (nombre or host)[:80]
    m["host"] = host[:255]
    m["usuario"] = str(datos.get("usuario", m.get("usuario", "")) or "").strip()[:80]
    m["clave"] = str(datos.get("clave", m.get("clave", "")) or "").strip()[:500]
    try:
        puerto = int(datos.get("puerto", m.get("puerto", 22)) or 22)
    except (TypeError, ValueError):
        puerto = 22
    m["puerto"] = min(65535, max(1, puerto))
    m["id"] = str(m.get("id") or ("mq" + uuid.uuid4().hex[:6]))
    return m


def hosts_ssh_config(ruta: Path | None = None) -> list[dict]:
    """Lee ~/.ssh/config y devuelve los Host usables (sin comodines)."""
    ruta = Path(ruta) if ruta else SSH_CONFIG
    try:
        lineas = ruta.read_text("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    equipos: list[dict] = []
    actual: dict | None = None

    def cerrar():
        if not actual or not actual.get("_alias"):
            return
        for alias in actual["_alias"]:
            if any(c in alias for c in "*?!") or not alias.strip():
                continue
            equipos.append({
                "nombre": alias,
                "host": actual.get("host") or alias,
                "usuario": actual.get("usuario", ""),
                "puerto": actual.get("puerto", 22),
                "clave": actual.get("clave", ""),
            })

    for cruda in lineas:
        linea = cruda.split("#", 1)[0].strip()
        if not linea:
            continue
        partes = linea.split(None, 1)
        clave = partes[0].lower()
        valor = partes[1].strip() if len(partes) > 1 else ""
        if clave == "host":
            cerrar()
            actual = {"_alias": [v for v in valor.split() if v]}
        elif clave == "match":
            cerrar()
            actual = None
        elif actual is None:
            continue
        elif clave == "hostname":
            actual["host"] = valor
        elif clave == "user":
            actual["usuario"] = valor
        elif clave == "port":
            try:
                actual["puerto"] = int(valor)
            except ValueError:
                actual["puerto"] = 22
        elif clave == "identityfile" and not actual.get("clave"):
            actual["clave"] = (valor.replace("%d", str(CASA))
                               .replace("%u", os.environ.get("USER", ""))
                               .strip('"\''))
    cerrar()
    return equipos


def argv_ssh(maquina: dict, remoto: list[str] | None = None,
             batch: bool = False) -> list[str]:
    """Orden para ssh: shell interactiva o un comando remoto (p. ej. tmux)."""
    host = str(maquina.get("host", "")).strip()
    usuario = str(maquina.get("usuario", "")).strip()
    destino = f"{usuario}@{host}" if usuario else host
    argv = ["ssh", "-o", "ServerAliveInterval=30", "-o", "ConnectTimeout=8"]
    if batch:
        argv += ["-o", "BatchMode=yes"]
    try:
        puerto = int(maquina.get("puerto") or 22)
    except (TypeError, ValueError):
        puerto = 22
    if puerto != 22:
        argv += ["-p", str(puerto)]
    clave = str(maquina.get("clave") or "").strip()
    if clave:
        clave = os.path.expanduser(clave)
        if os.path.isfile(clave):
            argv += ["-i", clave]
    if remoto:
        argv.append("-t")
    argv.append(destino)
    if remoto:
        argv.extend(remoto)
    return argv


def nombre_tmux(nombre: str) -> str:
    """Nombre de sesión tmux válido (letras, números, guion y guion bajo)."""
    base = unicodedata.normalize("NFKD", str(nombre or "").strip())
    base = "".join(c for c in base if not unicodedata.combining(c))
    limpio = re.sub(r"[^A-Za-z0-9_.-]+", "-", base).strip("-.")
    return (limpio or "timon")[:60]


def analizar_tmux(salida: str) -> list[dict]:
    """Convierte la salida de `tmux list-sessions -F` en sesiones."""
    sesiones = []
    for linea in (salida or "").splitlines():
        if not linea.strip():
            continue
        campos = linea.split("\t")
        nombre = campos[0].strip() if campos else ""
        if not nombre:
            continue
        try:
            ventanas = int(campos[2]) if len(campos) > 2 else 0
        except ValueError:
            ventanas = 0
        adjunta = campos[1].strip() if len(campos) > 1 else ""
        sesiones.append({"nombre": nombre, "ventanas": ventanas,
                         "adjunta": adjunta not in ("", "0")})
    return sesiones


def mensaje_ssh_error(texto: str) -> str:
    """Traduce los fallos de ssh/tmux a algo que el usuario pueda accionar."""
    bajo = (texto or "").lower()
    if "permission denied" in bajo:
        return "El equipo rechazó la conexión. Revisa la clave y tu agente SSH."
    if "host key verification failed" in bajo:
        return "La clave del equipo no coincide. Revisa ~/.ssh/known_hosts."
    if "could not resolve hostname" in bajo or "name or service not known" in bajo:
        return "No encuentro ese host. Revisa el nombre o la IP."
    if "no route to host" in bajo or "network is unreachable" in bajo:
        return "No hay ruta hasta ese equipo. ¿Está en la misma red?"
    if "connection refused" in bajo:
        return "El equipo rechazó la conexión en ese puerto."
    if "timed out" in bajo or "timeout" in bajo:
        return "El equipo no respondió a tiempo."
    if "tmux: command not found" in bajo or "tmux: not found" in bajo:
        return "El equipo no tiene tmux instalado. Instálalo para ver sus sesiones."
    if "tmux" in bajo and ("no server running" in bajo or "no sessions" in bajo
                           or "no such file or directory" in bajo):
        return "Sin sesiones tmux abiertas. Escribe un nombre arriba para crear una."
    lineas = [linea for linea in (texto or "").strip().splitlines() if linea.strip()]
    return lineas[-1] if lineas else "No pude consultar el equipo."


def escapar(texto: str) -> str:
    return GLib.markup_escape_text(str(texto or ""))


# ─────────────────────────── tareas ───────────────────────────

SEMILLA = [{
    "titulo": "Estrenar Timón",
    "proyecto": "Timón",
    "nota": "La cabina ya está montada. Marca lo que vayas probando.",
    "estado": "pendiente",
    "pasos": [
        {"texto": "Abrir otra terminal con Ctrl+Shift+T", "hecho": False},
        {"texto": "Dictar una tarea con el micrófono", "hecho": False},
        {"texto": "Preguntar algo a la IA local", "hecho": False},
    ],
}]


def leer_tareas() -> list[dict]:
    DATOS.mkdir(parents=True, exist_ok=True)
    if TAREAS.exists():
        try:
            datos = json.loads(TAREAS.read_text("utf-8"))
            tareas = datos.get("tareas", [])
            if isinstance(tareas, list):
                return tareas
        except Exception:
            try:
                TAREAS.replace(TAREAS.with_suffix(".roto.json"))
            except OSError:
                pass
    tareas = []
    for base in SEMILLA:
        t = dict(base)
        t["id"] = "ta" + uuid.uuid4().hex[:6]
        t["creada"] = ahora()
        t["actualizada"] = ahora()
        t["hecha_en"] = None
        tareas.append(t)
    guardar_tareas(tareas)
    return tareas


def guardar_tareas(tareas: list[dict]) -> None:
    DATOS.mkdir(parents=True, exist_ok=True)
    temporal = TAREAS.with_suffix(".tmp")
    temporal.write_text(json.dumps({"tareas": tareas}, ensure_ascii=False, indent=1), "utf-8")
    os.replace(temporal, TAREAS)


def normalizar_tarea(datos: dict, base: dict | None = None) -> dict:
    t = dict(base or {})
    for campo in ("titulo", "proyecto", "nota"):
        if campo in datos:
            valor = str(datos[campo] or "").strip()
            if campo == "titulo" and not valor:
                raise ValueError("La tarea necesita un título.")
            t[campo] = valor[:2000] if campo == "nota" else valor[:200]
    t.setdefault("titulo", "Sin título")
    t.setdefault("proyecto", "")
    t.setdefault("nota", "")
    if "pasos" in datos:
        pasos = []
        for paso in datos.get("pasos") or []:
            if isinstance(paso, str):
                pasos.append({"texto": paso.strip()[:300], "hecho": False})
            elif isinstance(paso, dict):
                texto = str(paso.get("texto", "")).strip()[:300]
                if texto:
                    pasos.append({"texto": texto, "hecho": bool(paso.get("hecho"))})
        t["pasos"] = pasos[:60]
    t.setdefault("pasos", [])
    if "continuar_en" in datos and datos["continuar_en"] in {"ia", "opencode", "terminal"}:
        t["continuar_en"] = datos["continuar_en"]
    t.setdefault("continuar_en", "ia")
    if "estado" in datos and datos["estado"] in {"pendiente", "curso", "hecha"}:
        if datos["estado"] == "hecha" and t.get("estado") != "hecha":
            t["hecha_en"] = ahora()
        if datos["estado"] != "hecha":
            t["hecha_en"] = None
        t["estado"] = datos["estado"]
    t.setdefault("estado", "pendiente")
    t.setdefault("creada", ahora())
    t["actualizada"] = ahora()
    return t


# ─────────────────────────── utilidades ───────────────────────────

def corregir_dictado(texto: str) -> str:
    s = str(texto or "").strip()
    cambios = [
        (r"(?<![\w@.-])open ?code(?![\w@.-])", "OpenCode"),
        (r"(?<![\w@.-])kathenix(?![\w@.-])", "Kathenix"),
        (r"(?<![\w@.-])tim[oó]n(?![\w@.-])", "Timón"),
        (r"(?<![\w@.-])whatsapp(?![\w@.-])", "WhatsApp"),
        (r"(?<![\w@.-])chat ?gpt(?![\w@.-])", "ChatGPT"),
        (r"(?<![\w@.-])open ?ai(?![\w@.-])", "OpenAI"),
    ]
    for patron, valor in cambios:
        s = re.sub(patron, valor, s, flags=re.IGNORECASE)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"([,;:!?])(?=[^\s\d.,;:!?…])", r"\1 ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    if s:
        s = re.sub(r"^([a-záéíóúüñ])", lambda m: m.group(1).upper(), s)
        s = re.sub(r"([.!?…]\s+)([a-záéíóúüñ])", lambda m: m.group(1) + m.group(2).upper(), s)
    return s


def corregir_dictado_terminal(texto: str) -> str:
    """Para la barra de la terminal: solo limpia espacios.

    Sin mayúsculas forzadas, sin «marcas» y sin tocar puntuación: un dictado
    puede ser un comando o una ruta y cualquier retoque lo rompe.
    """
    s = str(texto or "").strip()
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s


def _accion_valida(datos) -> bool:
    if not isinstance(datos, dict):
        return False
    tipo = datos.get("tipo")
    if tipo == "comando":
        return bool(str(datos.get("comando", "")).strip())
    if tipo == "archivo":
        return bool(str(datos.get("ruta", "")).strip())
    return False


def extraer_accion(texto: str):
    for bloque in re.findall(r"```(?:accion|action|json)?\s*\n(.*?)```", texto, re.S | re.I):
        try:
            datos = json.loads(bloque.strip())
        except Exception:
            continue
        if _accion_valida(datos):
            return datos
    decodificador = json.JSONDecoder()
    for indice, caracter in enumerate(texto):
        if caracter != "{":
            continue
        try:
            datos, _ = decodificador.raw_decode(texto[indice:])
        except Exception:
            continue
        if _accion_valida(datos):
            return datos
    return None


def extraer_decision(texto: str):
    if "?" not in texto:
        return None
    preguntas = re.findall(r"¿[^?]{4,220}\?", texto)
    if not preguntas:
        ultima = [linea.strip() for linea in texto.splitlines() if "?" in linea]
        if not ultima:
            return None
        preguntas = [ultima[-1][-220:]]
    pregunta = preguntas[-1].strip()
    opciones = []
    for linea in texto.splitlines():
        m = re.match(r"^\s*(\d+)[.)]\s+(.+)$", linea)
        if m:
            opciones.append(m.group(2).strip()[:80])
    if len(opciones) < 2:
        opciones = ["Sí", "No"]
    return pregunta, opciones[:3]


def clave_opencode() -> str | None:
    try:
        return json.loads(OPENCODE_CONFIG.read_text("utf-8")).get("password")
    except Exception:
        return None


def http_json(url: str, datos: dict | None = None, cabeceras: dict | None = None,
              tiempo: float = 5.0):
    cab = {"Content-Type": "application/json"}
    cab.update(cabeceras or {})
    cuerpo = json.dumps(datos).encode("utf-8") if datos is not None else None
    peticion = urllib.request.Request(
        url, data=cuerpo, headers=cab, method="POST" if cuerpo else "GET")
    with urllib.request.urlopen(peticion, timeout=tiempo) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def modelos_ollama() -> list[str]:
    try:
        datos = http_json(OLLAMA + "/api/tags", tiempo=3)
    except Exception:
        return []
    return [m.get("name") for m in datos.get("models", []) if m.get("name")]


def ollama_vivo() -> bool:
    try:
        http_json(OLLAMA + "/api/tags", tiempo=1.5)
        return True
    except Exception:
        return False


def sesiones_opencode() -> tuple[bool, list[dict], str]:
    clave = clave_opencode()
    if not clave:
        return False, [], "Falta la clave de OpenCode"
    import base64
    token = base64.b64encode(f"opencode:{clave}".encode()).decode()
    try:
        datos = http_json(OPENCODE + "/api/session", tiempo=4,
                          cabeceras={"Authorization": f"Basic {token}"})
    except Exception:
        return False, [], "OpenCode no responde"
    lista = datos.get("data") if isinstance(datos, dict) else datos
    sesiones = []
    for s in lista or []:
        if not isinstance(s, dict):
            continue
        t = s.get("time") or {}
        sesiones.append({
            "id": s.get("id"),
            "titulo": s.get("title") or "Sesión sin título",
            "carpeta": (s.get("location") or {}).get("directory") or "",
            "actualizada": (t.get("updated") or 0) / 1000,
            "ocupada": bool(t.get("busy")) and (not t.get("idle") or t["busy"] > t["idle"]),
            "modelo": (s.get("model") or {}).get("id") or "",
        })
    sesiones.sort(key=lambda x: x["actualizada"], reverse=True)
    return True, sesiones, ""


def todos_opencode() -> dict[str, list[dict]]:
    import sqlite3
    if not OPENCODE_DB.exists():
        return {}
    try:
        conexion = sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True)
        filas = conexion.execute(
            "select session_id, content, status, position from todo "
            "order by session_id, position").fetchall()
        conexion.close()
    except Exception:
        return {}
    mapa: dict[str, list[dict]] = {}
    for session_id, content, status, position in filas:
        mapa.setdefault(session_id, []).append({
            "texto": content, "estado": status, "posicion": position,
        })
    return mapa


def relativo(segundos: float) -> str:
    if not segundos:
        return ""
    s = max(1, time.time() - segundos)
    if s < 60:
        return "hace un momento"
    if s < 3600:
        return f"hace {int(s // 60)} min"
    if s < 86400:
        return f"hace {int(s // 3600)} h"
    if s < 86400 * 6:
        return f"hace {int(s // 86400)} d"
    return time.strftime("%d/%m/%Y", time.localtime(segundos))


def con_estilo(widget, *clases):
    contexto = widget.get_style_context()
    for clase in clases:
        contexto.add_class(clase)
    return widget


def etiqueta(texto: str = "", clase: str | None = None, xalign: float = 0.0) -> Gtk.Label:
    lbl = Gtk.Label(label=texto)
    lbl.set_xalign(xalign)
    if clase:
        con_estilo(lbl, clase)
    return lbl


def icono_disponible(nombres: list[str], reserva: str = "image-missing-symbolic") -> str:
    tema = Gtk.IconTheme.get_default()
    for nombre in nombres:
        if tema.has_icon(nombre):
            return nombre
    return reserva


def icono_boton(nombre: str, tooltip: str) -> Gtk.Button:
    boton = Gtk.Button()
    boton.set_image(Gtk.Image.new_from_icon_name(nombre, Gtk.IconSize.BUTTON))
    boton.set_relief(Gtk.ReliefStyle.NONE)
    boton.set_tooltip_text(tooltip)
    con_estilo(boton, "icono")
    return boton


# ─────────────────────────── ventana ───────────────────────────


class Ventana(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, enfoque: bool = False, vista: str = "terminal"):
        super().__init__(application=app, title="Timón")
        self.set_default_size(1220, 780)
        self.set_position(Gtk.WindowPosition.CENTER)
        icono = PUBLICO / "icono-512.png"
        if icono.exists():
            try:
                self.set_icon_from_file(str(icono))
            except Exception:
                pass
        self.cfg = cargar_config()
        self.sesion_inicio = time.time()
        self.tareas = leer_tareas()
        self.maquinas = leer_maquinas()
        self.terminales: list[dict] = []
        self.sesiones: list[dict] = []
        self.paneles_split: list[dict] = []
        self.paned: Gtk.Paned | None = None
        self._dialogo_personalizar = None
        self.botones_nav: dict[str, Gtk.Button] = {}
        self.vista = "terminal"
        self.completo = False
        self.ultimo_editable = None
        self.grabando = False
        self.proceso_grabacion: subprocess.Popen | None = None
        self.ruta_grabacion = ""
        self.historial_ia: list[dict] = []
        self.ia_actual = ""
        self.accion_actual = None
        self._aviso_id = 0
        self.notif_oculta = False
        self._recordatorio_id = None
        self._notif_arrastre = None
        self._notif_firma = None
        self._construir()
        self.connect("key-press-event", self._tecla)
        self.connect("size-allocate", lambda *_: self._ajustar_rail_tareas())
        self.connect("destroy", lambda *_: self._parar_grabacion(silencioso=True))
        demo = os.environ.get("TIMON_DEMO_TERM")
        if demo:
            self.nueva_terminal(argv=["bash", "-lc", f"{demo}; exec bash"])
        else:
            self.nueva_terminal()
        GLib.timeout_add(800, self._actualizar_estado)
        GLib.timeout_add_seconds(40, self._actualizar_estado)
        GLib.timeout_add_seconds(5, self._refrescar_notificacion)
        self.recargar_tareas()
        self.cargar_modelos()
        self.cargar_sesiones()
        GLib.timeout_add_seconds(30, self._refrescar_sesiones)
        self.aplicar_config()
        if self.cfg.get("dividida"):
            self.alternar_dividida(True)

    # ── armazón ──────────────────────────────────────────────
    def _construir(self):
        self.hb = Gtk.HeaderBar()
        self.hb.set_show_close_button(True)
        self.hb.set_title("Timón")
        self.hb.set_subtitle("Terminal")
        self.set_titlebar(self.hb)

        self.proveedor_cfg = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.proveedor_cfg,
            Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self.bt_rail = icono_boton(icono_disponible(["sidebar-show-symbolic", "open-menu-symbolic"]),
                                   "Ocultar o mostrar la barra lateral")
        self.bt_rail.connect("clicked", lambda *_: self.alternar_rail())
        self.hb.pack_start(self.bt_rail)

        self.bt_notif = icono_boton(
            icono_disponible(["preferences-system-notifications-symbolic", "alarm-symbolic"]),
            "Mostrar u ocultar el aviso de tareas")
        self.bt_notif.connect("clicked", lambda *_: self.alternar_notificacion())
        self.hb.pack_end(self.bt_notif)

        self.bt_personalizar = icono_boton(
            icono_disponible(["preferences-desktop-theme-symbolic", "applications-graphics-symbolic"]),
            "Personalizar la interfaz")
        self.bt_personalizar.connect("clicked", lambda *_: self.abrir_personalizar())
        self.hb.pack_end(self.bt_personalizar)

        self.bt_dividir = icono_boton(
            icono_disponible(["view-dual-symbolic", "view-grid-symbolic", "view-restore-symbolic"]),
            "Dos terminales juntas (Ctrl+Shift+D)")
        self.bt_dividir.connect("clicked", lambda *_: self.alternar_dividida())
        self.hb.pack_end(self.bt_dividir)

        self.mic = icono_boton("audio-input-microphone-symbolic", "Dictar con Whisper local")
        self.mic.connect("clicked", lambda *_: self.alternar_dictado())
        self.hb.pack_end(self.mic)
        self.bt_nueva = icono_boton("tab-new-symbolic", "Nueva terminal (Ctrl+Shift+T)")
        self.bt_nueva.connect("clicked", lambda *_: self.nueva_terminal())
        self.hb.pack_end(self.bt_nueva)
        self.bt_completo = icono_boton("view-fullscreen-symbolic", "Pantalla completa (Ctrl+Shift+F)")
        self.bt_completo.connect("clicked", lambda *_: self.alternar_completo())
        self.hb.pack_end(self.bt_completo)

        self.rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        con_estilo(self.rail, "rail")
        self.rail.set_size_request(214, -1)

        marca = Gtk.Label()
        marca.set_xalign(0)
        marca.set_markup("<span font_desc='Story Master 26'>Timón</span>")
        con_estilo(marca, "marca")
        sub = etiqueta("CABINA DE TRABAJO", "marca-sub")
        caja_marca = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        caja_marca.set_margin_start(4)
        caja_marca.pack_start(marca, False, False, 0)
        caja_marca.pack_start(sub, False, False, 0)
        self.rail.pack_start(caja_marca, False, False, 26)

        self._nav("terminal", "Terminal", "utilities-terminal-symbolic")
        self._nav("tareas", "Tareas", "view-list-symbolic")
        self._nav("ia", "IA local", "applications-science-symbolic")
        self._nav("opencode", "OpenCode", "system-run-symbolic")
        self._nav("equipos", "Equipos", icono_disponible(
            ["folder-remote-symbolic", "network-server-symbolic", "computer-symbolic"]))

        self.rail_tareas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        con_estilo(self.rail_tareas, "rail-opencode")
        self.rail_tareas.set_margin_start(22)
        self.rail_tareas.set_margin_end(10)
        self.rail_tareas.set_margin_top(4)
        cabecera_t = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.rail_tareas_titulo = etiqueta("TERMINADAS", "rail-sub")
        cabecera_t.pack_start(self.rail_tareas_titulo, True, True, 0)
        refrescar_t = Gtk.Button(label="↻")
        con_estilo(refrescar_t, "rail-sub-refresh")
        refrescar_t.set_tooltip_text("Recargar tareas terminadas")
        refrescar_t.connect("clicked", lambda *_: self._releer_tareas())
        cabecera_t.pack_end(refrescar_t, False, False, 0)
        self.rail_tareas.pack_start(cabecera_t, False, False, 0)
        self.rail_tareas_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.rail_tareas.pack_start(self.rail_tareas_lista, False, False, 0)
        ver_todas = Gtk.Button(label="Ver tareas")
        con_estilo(ver_todas, "rail-ver")
        ver_todas.connect("clicked", lambda *_: self.ir("tareas"))
        self.rail_tareas.pack_start(ver_todas, False, False, 0)
        self.rail_tareas.set_no_show_all(True)
        self.rail_tareas.hide()
        self.rail.pack_start(self.rail_tareas, False, False, 0)
        self._hay_terminadas = False

        self.rail_equipos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        con_estilo(self.rail_equipos, "rail-opencode")
        self.rail_equipos.set_margin_start(22)
        self.rail_equipos.set_margin_end(10)
        self.rail_equipos.set_margin_top(4)
        cabecera_eq = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.rail_equipos_titulo = Gtk.Button(label="EQUIPOS")
        con_estilo(self.rail_equipos_titulo, "rail-sub-refresh")
        self.rail_equipos_titulo.set_relief(Gtk.ReliefStyle.NONE)
        self.rail_equipos_titulo.set_tooltip_text("Equipos por SSH")
        self.rail_equipos_titulo.connect("clicked", lambda *_: self.ir("equipos"))
        cabecera_eq.pack_start(self.rail_equipos_titulo, True, True, 0)
        anadir_eq = Gtk.Button(label="＋")
        con_estilo(anadir_eq, "rail-sub-refresh")
        anadir_eq.set_relief(Gtk.ReliefStyle.NONE)
        anadir_eq.set_tooltip_text("Añadir un equipo")
        anadir_eq.connect("clicked", lambda *_: self.dialogo_equipo(None))
        cabecera_eq.pack_end(anadir_eq, False, False, 0)
        self.rail_equipos.pack_start(cabecera_eq, False, False, 0)
        self.rail_equipos_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.rail_equipos.pack_start(self.rail_equipos_lista, False, False, 0)
        self.rail_equipos.set_no_show_all(True)
        self.rail_equipos.hide()
        self.rail.pack_start(self.rail_equipos, False, False, 0)

        relleno = Gtk.Box()
        self.rail.pack_start(relleno, True, True, 0)

        self.punto_ollama = Gtk.Label()
        self.punto_ollama.set_xalign(0)
        self.punto_opencode = Gtk.Label()
        self.punto_opencode.set_xalign(0)
        for lbl in (self.punto_ollama, self.punto_opencode):
            con_estilo(lbl, "estado")
            lbl.set_margin_start(4)
            self.rail.pack_start(lbl, False, False, 4)
        nota = etiqueta("Tareas y terminales, aquí.\nNada sale del equipo.", "rail-nota")
        self.rail.pack_start(nota, False, False, 18)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(140)
        self.stack.add_named(self._vista_terminal(), "terminal")
        self.stack.add_named(self._vista_tareas(), "tareas")
        self.stack.add_named(self._vista_ia(), "ia")
        self.stack.add_named(self._vista_opencode(), "opencode")
        self.stack.add_named(self._vista_equipos(), "equipos")

        self.overlay = Gtk.Overlay()
        self.overlay.add(self.stack)
        self.boton_salir = Gtk.Button(label="  Salir · Ctrl+Shift+F  ")
        self.boton_salir.set_halign(Gtk.Align.END)
        self.boton_salir.set_valign(Gtk.Align.START)
        self.boton_salir.set_margin_top(10)
        self.boton_salir.set_margin_end(12)
        self.boton_salir.set_no_show_all(True)
        con_estilo(self.boton_salir, "salir")
        self.boton_salir.connect("clicked", lambda *_: self.alternar_completo(False))
        self.overlay.add_overlay(self.boton_salir)

        self.notif = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        con_estilo(self.notif, "notificacion")
        self.notif.set_size_request(320, -1)
        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.notif_cab_evento = Gtk.EventBox()
        self.notif_cab_evento.set_visible_window(False)
        arrastre = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        grip = Gtk.Label(label="⋮⋮")
        grip.set_tooltip_text("Arrastra desde aquí para mover el aviso")
        con_estilo(grip, "notif-grip")
        self.notif_titulo = Gtk.Label()
        self.notif_titulo.set_xalign(0)
        con_estilo(self.notif_titulo, "notif-titulo")
        arrastre.pack_start(grip, False, False, 0)
        arrastre.pack_start(self.notif_titulo, True, True, 0)
        self.notif_cab_evento.add(arrastre)
        self.notif_cab_evento.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.notif_cab_evento.connect("button-press-event", self._notif_press)
        self.notif_cab_evento.connect("motion-notify-event", self._notif_motion)
        self.notif_cab_evento.connect("button-release-event", self._notif_release)
        cab.pack_start(self.notif_cab_evento, True, True, 0)
        self.bt_recordar = icono_boton(
            icono_disponible(["alarm-symbolic", "appointment-new-symbolic"]),
            "Programar un recordatorio")
        self.bt_recordar.connect("clicked", lambda *_: self.abrir_recordatorio())
        cab.pack_end(self.bt_recordar, False, False, 0)
        self.bt_quitar_notif = icono_boton("window-close-symbolic", "Quitar el aviso")
        self.bt_quitar_notif.connect("clicked", lambda *_: self.ocultar_notificacion())
        cab.pack_end(self.bt_quitar_notif, False, False, 0)
        self.notif.pack_start(cab, False, False, 0)
        self.notif_cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.notif.pack_start(self.notif_cuerpo, False, False, 0)
        self.notif.hide()

        self.aviso = Gtk.Label(label="")
        self.aviso.set_xalign(0)
        self.aviso.set_margin_start(16)
        self.aviso.set_margin_end(16)
        self.aviso.set_margin_top(6)
        self.aviso.set_margin_bottom(6)
        con_estilo(self.aviso, "aviso")
        self.aviso_reveal = Gtk.Revealer()
        self.aviso_reveal.add(self.aviso)
        self.aviso_reveal.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)

        derecha = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        derecha.pack_start(self.overlay, True, True, 0)
        derecha.pack_start(self.aviso_reveal, False, False, 0)

        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.caja_principal = caja
        self.derecha = derecha
        caja.pack_start(self.rail, False, False, 0)
        caja.pack_start(derecha, True, True, 0)
        self.overlay_ventana = Gtk.Overlay()
        self.overlay_ventana.add(caja)
        self.add(self.overlay_ventana)
        self.overlay_ventana.add_overlay(self.notif)
        self.overlay_ventana.connect("size-allocate", lambda *_: self._colocar_notificacion())
        self._colocar_notificacion()
        GLib.idle_add(self._colocar_notificacion)
        self.show_all()
        self.aviso_reveal.set_reveal_child(False)
        self.boton_salir.hide()

    def _nav(self, clave: str, texto: str, icono: str):
        caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11)
        img = Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.BUTTON)
        img.set_pixel_size(18)
        caja.pack_start(img, False, False, 0)
        caja.pack_start(Gtk.Label(label=texto), False, False, 0)
        caja.set_halign(Gtk.Align.START)
        boton = Gtk.Button()
        boton.add(caja)
        boton.set_relief(Gtk.ReliefStyle.NONE)
        boton.set_margin_start(10)
        boton.set_margin_end(10)
        boton.set_margin_top(2)
        boton.set_margin_bottom(2)
        con_estilo(boton, "nav")
        boton.connect("clicked", lambda *_: self.ir(clave))
        self.rail.pack_start(boton, False, False, 0)
        self.botones_nav[clave] = boton

    def ir(self, vista: str):
        if vista not in {"terminal", "tareas", "ia", "opencode", "equipos"}:
            return
        self.vista = vista
        self.stack.set_visible_child_name(vista)
        self.hb.set_subtitle({"terminal": "Terminal", "tareas": "Tareas",
                              "ia": "IA local", "opencode": "OpenCode",
                              "equipos": "Equipos por SSH"}[vista])
        for clave, boton in self.botones_nav.items():
            contexto = boton.get_style_context()
            if clave == vista:
                contexto.add_class("activo")
            else:
                contexto.remove_class("activo")
        if vista == "tareas":
            self.recargar_tareas()
        elif vista == "ia":
            self.cargar_modelos()
        elif vista == "opencode":
            self.cargar_sesiones()
        elif vista == "equipos":
            self.recargar_equipos()
        elif vista == "terminal":
            if self.stack_terminal.get_visible_child_name() == "dividida":
                self._enfocar_split()
            else:
                self._enfocar_terminal()

    # ── terminal ─────────────────────────────────────────────
    def _vista_terminal(self) -> Gtk.Widget:
        self.stack_terminal = Gtk.Stack()
        self.stack_terminal.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack_terminal.set_transition_duration(120)
        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.notebook.set_show_border(False)
        con_estilo(self.notebook, "terminales")
        self.stack_terminal.add_named(self.notebook, "pestanas")
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja.pack_start(self.stack_terminal, True, True, 0)
        caja.pack_start(self._barra_compose(), False, False, 0)
        return caja

    def _barra_compose(self) -> Gtk.Widget:
        """Barra de chat para escribir o dictar a la terminal activa."""
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        con_estilo(barra, "compose")
        barra.set_margin_start(10)
        barra.set_margin_end(10)
        barra.set_margin_top(6)
        barra.set_margin_bottom(6)
        self.compose_destino = etiqueta("→", "compose-destino")
        self.compose_destino.set_max_width_chars(14)
        self.compose_destino.set_ellipsize(Pango.EllipsizeMode.END)
        barra.pack_start(self.compose_destino, False, False, 0)
        self.term_entrada = Gtk.Entry()
        self.term_entrada.set_placeholder_text(
            "Escribe o dicta para la terminal activa · Enter envía")
        self.term_entrada.set_hexpand(True)
        self.term_entrada.connect("focus-in-event", self._recordar_editable)
        self.term_entrada.connect("activate", lambda *_: self.enviar_a_terminal())
        con_estilo(self.term_entrada, "entrada")
        barra.pack_start(self.term_entrada, True, True, 0)
        mic = icono_boton("audio-input-microphone-symbolic",
                          "Dictar para la terminal activa (el texto entra en la barra)")
        mic.connect("clicked", lambda *_: self.alternar_dictado(self.term_entrada))
        barra.pack_start(mic, False, False, 0)
        enviar = Gtk.Button(label="Enviar")
        con_estilo(enviar, "primario")
        enviar.connect("clicked", lambda *_: self.enviar_a_terminal())
        barra.pack_start(enviar, False, False, 0)
        self.compose = barra
        self.notebook.connect("switch-page", lambda *_: self._actualizar_destino())
        self.notebook.connect("notify::page", lambda *_: self._actualizar_destino())
        return barra

    def _terminal_destino(self):
        """Devuelve (vte, nombre visible) de la terminal que recibe el texto."""
        if self.stack_terminal.get_visible_child_name() == "dividida" and self.paneles_split:
            foco = self.get_focus()
            for indice, panel in enumerate(self.paneles_split):
                if foco is panel["term"]:
                    return panel["term"], f"Terminal {indice + 1}"
            return self.paneles_split[0]["term"], "Terminal 1"
        actual = self._terminal_actual()
        if actual:
            return actual["term"], actual["titulo"]
        return None, "sin terminal"

    def _actualizar_destino(self):
        if not hasattr(self, "compose_destino"):
            return
        _term, nombre = self._terminal_destino()
        self.compose_destino.set_markup(
            f"<span foreground='{self.cfg['tenue']}'>→ {escapar(nombre)}</span>")

    def enviar_a_terminal(self, texto: str | None = None):
        if texto is None:
            texto = self.term_entrada.get_text()
        texto = str(texto).strip()
        if not texto:
            return
        term, nombre = self._terminal_destino()
        if term is None:
            self.avisar("No hay una terminal activa.", malo=True)
            return
        try:
            term.feed_child((texto + "\n").encode("utf-8"))
        except Exception as error:
            self.avisar(f"No pude enviar a la terminal: {error}", malo=True)
            return
        self.term_entrada.set_text("")
        self.term_entrada.grab_focus()
        self.avisar(f"Enviado a {nombre}.")

    def _estilo_vte(self, term):
        term.set_font(Pango.FontDescription(f"{self.cfg['fuente_term']} {self.cfg['tam_term']}"))
        fg = Gdk.RGBA(); fg.parse(self.cfg["terminal_texto"])
        bg = Gdk.RGBA(); bg.parse(self.cfg["terminal_fondo"])
        paleta = []
        for color in PALETAS.get(self.cfg.get("paleta"), PALETAS["timon"]):
            c = Gdk.RGBA(); c.parse(color); paleta.append(c)
        term.set_colors(fg, bg, paleta)
        term.set_color_foreground(fg)
        term.set_color_background(bg)
        cursor = Gdk.RGBA(); cursor.parse(self.cfg["acento"])
        try:
            term.set_color_cursor(cursor)
        except Exception:
            pass

    def _crear_vte(self, cwd: str, argv: list[str]):
        term = Vte.Terminal()
        term.set_scrollback_lines(12000)
        term.set_cursor_blink_mode(Vte.CursorBlinkMode.ON)
        term.set_cursor_shape(Vte.CursorShape.IBEAM)
        self._estilo_vte(term)
        entorno = dict(os.environ)
        entorno["TERM"] = "xterm-256color"
        entorno["COLORTERM"] = "truecolor"
        ruta = f"{CASA}/.opencode/bin"
        if ruta not in entorno.get("PATH", ""):
            entorno["PATH"] = ruta + ":" + entorno.get("PATH", "")
        envv = [f"{k}={v}" for k, v in entorno.items()]
        try:
            term.spawn_async(Vte.PtyFlags.DEFAULT, cwd, argv, envv,
                             GLib.SpawnFlags.DEFAULT, None, None, -1, None, None, None)
        except Exception as error:
            self.avisar(f"No pude abrir la terminal: {error}", malo=True)
            return None
        return term

    def nueva_terminal(self, titulo: str = "Shell", cwd: str | None = None,
                       argv: list[str] | None = None):
        cwd = cwd if cwd and os.path.isdir(cwd) else str(CASA)
        if argv is None:
            argv = [os.environ.get("SHELL") or "/bin/bash"]
        term = self._crear_vte(cwd, argv)
        if term is None:
            return None
        caja_tab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        etiqueta_tab = Gtk.Label(label=titulo)
        caja_tab.pack_start(etiqueta_tab, False, False, 0)
        cerrar = Gtk.Button()
        cerrar.set_image(Gtk.Image.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU))
        cerrar.set_relief(Gtk.ReliefStyle.NONE)
        cerrar.set_tooltip_text("Cerrar terminal")
        con_estilo(cerrar, "cerrar-tab")
        caja_tab.pack_end(cerrar, False, False, 0)
        caja_tab.show_all()
        pagina = self.notebook.append_page(term, caja_tab)
        registro = {"term": term, "caja": caja_tab, "etiqueta": etiqueta_tab,
                    "titulo": titulo, "pagina": pagina, "viva": True}
        self.terminales.append(registro)
        cerrar.connect("clicked", lambda *_: self.cerrar_terminal(registro))
        term.connect("child-exited", lambda *_: self._terminal_terminada(registro))
        term.show()
        self.stack_terminal.set_visible_child_name("pestanas")
        self.notebook.set_current_page(pagina)
        term.grab_focus()
        if self.completo:
            self.notebook.set_show_tabs(False)
        self._actualizar_destino()
        return registro

    def _crear_paneles_split(self):
        if self.paned is not None:
            return
        orientacion = (Gtk.Orientation.VERTICAL if self.cfg.get("dividida_vertical")
                       else Gtk.Orientation.HORIZONTAL)
        self.paned = Gtk.Paned.new(orientacion)
        self.stack_terminal.add_named(self.paned, "dividida")
        for indice in range(2):
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            cab.set_margin_start(10)
            cab.set_margin_top(5)
            cab.set_margin_bottom(3)
            etiqueta = Gtk.Label(label=f"Terminal {indice + 1}")
            etiqueta.set_xalign(0)
            con_estilo(etiqueta, "split-titulo")
            cab.pack_start(etiqueta, False, False, 0)
            con_estilo(cab, "split-cab")
            term = self._crear_vte(str(CASA), [os.environ.get("SHELL") or "/bin/bash"])
            caja.pack_start(cab, False, False, 0)
            if term is None:
                caja.pack_start(etiqueta("No pude abrir esta terminal.", "nota"), True, True, 0)
            else:
                caja.pack_start(term, True, True, 0)
            if indice == 0:
                self.paned.pack1(caja, True, False)
            else:
                self.paned.pack2(caja, True, False)
            if term is not None:
                term.connect("focus-in-event", lambda *_: (self._actualizar_destino(), False)[1])
                self.paneles_split.append({"caja": caja, "cab": cab, "term": term, "etiqueta": etiqueta})
        self.paned.show_all()
        self._refrescar_cabeceras_split()

    def alternar_dividida(self, estado: bool | None = None):
        nuevo = (self.stack_terminal.get_visible_child_name() != "dividida") if estado is None else bool(estado)
        if not nuevo and self.paned is None:
            self.cfg["dividida"] = False
            guardar_config(self.cfg)
            self.bt_dividir.get_style_context().remove_class("activo")
            self.stack_terminal.set_visible_child_name("pestanas")
            return
        self._crear_paneles_split()
        if self.paned is None:
            return
        self.stack_terminal.set_visible_child_name("dividida" if nuevo else "pestanas")
        self.cfg["dividida"] = nuevo
        guardar_config(self.cfg)
        if nuevo:
            self.bt_dividir.get_style_context().add_class("activo")
            self._enfocar_split()
        else:
            self.bt_dividir.get_style_context().remove_class("activo")
            self._enfocar_terminal()
        self._refrescar_cabeceras_split()
        self._actualizar_destino()

    def _refrescar_cabeceras_split(self):
        for panel in self.paneles_split:
            panel["cab"].set_visible(not self.completo)

    def _enfocar_split(self):
        if self.paneles_split:
            self.paneles_split[0]["term"].grab_focus()
        self._actualizar_destino()

    def _terminal_terminada(self, registro):
        registro["viva"] = False
        etiqueta = registro["etiqueta"]
        if "terminada" not in etiqueta.get_text():
            etiqueta.set_text(etiqueta.get_text() + " · terminada")
            con_estilo(etiqueta, "terminada")

    def cerrar_terminal(self, registro):
        if registro not in self.terminales:
            return
        indice = self.notebook.page_num(registro["term"])
        if indice >= 0:
            self.notebook.remove_page(indice)
        registro["term"].destroy()
        self.terminales.remove(registro)
        if not self.terminales:
            if self.completo:
                self.alternar_completo(False)
        else:
            self._enfocar_terminal()
        self._actualizar_destino()

    def _terminal_actual(self):
        indice = self.notebook.get_current_page()
        if indice < 0:
            return None
        for registro in self.terminales:
            if self.notebook.page_num(registro["term"]) == indice:
                return registro
        return None

    def _enfocar_terminal(self):
        if not self.terminales:
            return
        indice = self.notebook.get_current_page()
        if indice < 0:
            self.notebook.set_current_page(0)
        actual = self._terminal_actual()
        if actual:
            actual["term"].grab_focus()

    def _css_config(self) -> str:
        c = self.cfg
        densidad = c.get("densidad", "normal")
        if densidad == "compacta":
            tarjeta_pad = "8px 10px"; boton_pad = "4px 8px"; nav_pad = "7px 10px"
        elif densidad == "amplia":
            tarjeta_pad = "16px 18px"; boton_pad = "8px 14px"; nav_pad = "12px 14px"
        else:
            tarjeta_pad = "12px 14px"; boton_pad = "6px 11px"; nav_pad = "10px 12px"
        imagen = c.get("imagen_rail") or ""
        if imagen and os.path.isfile(imagen):
            ruta = "file://" + urllib.request.pathname2url(os.path.abspath(imagen))
            rail_fondo = (f'background-image: linear-gradient(rgba(35, 6, 7, .72), '
                          f'rgba(20, 4, 4, .9)), url("{ruta}"); background-size: cover;')
        else:
            rail_fondo = (f"background-image: linear-gradient(168deg, {c['vino']}, "
                          f"#240506);")
        return f"""
        window {{ background-color: {c['fondo']}; color: {c['texto']};
                  font-family: "{c['fuente_ui']}"; font-size: {int(c['tam_ui'])}px; }}
        headerbar {{ background-image: none; background-color: {c['superficie']};
                     color: {c['texto']}; }}
        headerbar .title {{ color: {c['texto']}; }}
        .rail {{ {rail_fondo} }}
        .marca {{ color: {c['texto']}; }}
        headerbar .subtitle {{ color: {c['tenue']}; }}
        headerbar button {{ color: {c['texto']}; }}
        headerbar button:hover {{ background-color: {c['boton']}; }}
        .nav {{ color: {c['texto']}; padding: {nav_pad}; }}
        .nav.activo {{ background-color: {c['vino']}; color: {c['texto']};
                       box-shadow: inset 3px 0 0 {c['acento']}; }}
        .estado, .rail-nota, .contador, .nota, .rotulo, .marca-sub {{ color: {c['tenue']}; }}
        .tarjeta {{ background-color: {c['superficie']}; border-color: {c['borde']};
                    padding: {tarjeta_pad}; }}
        .chip {{ color: {c['acento']}; border-color: {c['acento']};
                 background-color: rgba(193, 154, 91, .12); }}
        .resumen, .tarea-titulo {{ color: {c['texto']}; }}
        button.continuar {{ background-color: {c['acento']}; border-color: {c['acento']};
                            color: {c['fondo']}; }}
        .siguiente, .notif-siguiente {{ color: {c['tenue']}; }}
        .resumen {{ font-size: {int(c['tam_ui']) + 1}px; }}
        .tarea-titulo {{ font-size: {int(c['tam_ui'])}px; }}
        .nota, .contador {{ font-size: {max(9, int(c['tam_ui']) - 1)}px; }}
        button {{ background-color: {c['boton']}; border-color: {c['borde']};
                  color: {c['texto']}; padding: {boton_pad}; }}
        button.primario {{ background-color: {c['vino']}; border-color: {c['vino']};
                           color: #fbf4e6; }}
        notebook, notebook > header {{ background-color: {c['fondo']}; }}
        notebook tab {{ background-color: {c['superficie']}; border-color: {c['borde']};
                        color: {c['tenue']}; }}
        notebook tab:checked {{ background-color: {c['vino']}; color: {c['texto']};
                                border-color: {c['vino']}; }}
        entry, textview, textview text {{ background-color: {c['superficie']};
                                          color: {c['texto']}; border-color: {c['borde']}; }}
        combobox button {{ background-color: {c['boton']}; color: {c['texto']};
                           border-color: {c['borde']}; }}
        dialog {{ background-color: {c['fondo']}; color: {c['texto']}; }}
        checkbutton check {{ background-color: {c['superficie']};
                             border-color: {c['borde']}; }}
        scrollbar slider {{ background-color: {c['borde']}; }}
        frame {{ border-color: {c['borde']}; }}
        progressbar trough {{ background-color: {c['borde']}; }}
        progressbar progress {{ background-image: none; background-color: {c['acento']}; }}
        .chat, .chat text {{ background-color: {c['fondo']}; }}
        .split-cab {{ background-color: {c['superficie']}; border-bottom: 1px solid {c['borde']}; }}
        .split-titulo {{ color: {c['tenue']}; }}
        .salir {{ background-color: {c['superficie']}; border-color: {c['acento']};
                  color: {c['texto']}; }}
        .notificacion {{ background-color: {c['superficie']}; border-color: {c['borde']}; }}
        .accion-caja {{ background-color: {c['superficie']}; border-color: {c['acento']}; }}
        .accion-titulo {{ color: {c['acento']}; }}
        .accion-detalle {{ color: {c['texto']}; }}
        .decision {{ background-color: {c['vino']}; border-color: {c['acento']}; }}
        .split-cab {{ background-color: {c['superficie']}; border-color: {c['borde']}; }}
        .rail-opencode {{ border-color: {c['borde']}; }}
        .rail-sub, .rail-sub-refresh, .rail-ver {{ color: {c['tenue']}; }}
        .rail-tarea {{ background-color: transparent; border-color: transparent; color: {c['texto']}; }}
        .rail-tarea:hover {{ background-color: {c['boton']}; }}
        .chip-tarea {{ color: {c['acento']}; border-color: {c['acento']}; }}
        .chip-tenue {{ color: {c['tenue']}; border-color: {c['borde']}; }}
        .compose {{ background-color: {c['superficie']}; border-top: 1px solid {c['borde']}; }}
        .compose-destino {{ color: {c['tenue']}; font-size: {max(9, int(c['tam_ui']) - 2)}px; }}
        .notif-entrada {{ background-color: {c['superficie']}; border-color: {c['borde']}; }}
        """

    def _aplicar_css(self):
        try:
            self.proveedor_cfg.load_from_data(self._css_config().encode("utf-8"))
        except Exception as error:
            print(f"CSS config: {error}", file=sys.stderr)
            self.avisar(f"No pude aplicar el tema: {error}", malo=True)

    def aplicar_config(self):
        try:
            ancho = max(170, min(340, int(self.cfg.get("sidebar", 214))))
        except (TypeError, ValueError):
            ancho = 214
        self.cfg["sidebar"] = ancho
        self.rail.set_size_request(ancho, -1)
        self.rail.set_visible(bool(self.cfg.get("sidebar_visible", True)) and not self.completo)
        if self.cfg.get("sidebar_visible", True):
            self.bt_rail.get_style_context().add_class("activo")
        else:
            self.bt_rail.get_style_context().remove_class("activo")
        try:
            self.caja_principal.reorder_child(
                self.rail, 1 if self.cfg.get("sidebar_lado") == "derecha" else 0)
        except Exception:
            pass
        if self.paned is not None:
            self.paned.set_orientation(
                Gtk.Orientation.VERTICAL if self.cfg.get("dividida_vertical")
                else Gtk.Orientation.HORIZONTAL)
        self._aplicar_css()
        for registro in self.terminales:
            self._estilo_vte(registro["term"])
        for panel in self.paneles_split:
            self._estilo_vte(panel["term"])
        if hasattr(self, "ia_buffer"):
            for nombre, clave in (("quien", "acento"), ("texto", "texto"), ("tenue", "tenue")):
                try:
                    self.ia_buffer.get_tag_table().lookup(nombre).set_property(
                        "foreground", self.cfg[clave])
                except Exception:
                    pass
        self.queue_draw()
        self._colocar_notificacion()
        self._ajustar_rail_tareas()

    def alternar_rail(self, estado: bool | None = None):
        visible = (not self.rail.get_visible()) if estado is None else bool(estado)
        self.cfg["sidebar_visible"] = visible
        guardar_config(self.cfg)
        self.rail.set_visible(visible and not self.completo)
        self._colocar_notificacion()
        self._ajustar_rail_tareas()
        if visible:
            self.bt_rail.get_style_context().add_class("activo")
        else:
            self.bt_rail.get_style_context().remove_class("activo")

    def alternar_completo(self, estado: bool | None = None):
        nuevo = (not self.completo) if estado is None else bool(estado)
        if nuevo and not self.terminales:
            self.nueva_terminal()
        self.completo = nuevo
        if nuevo:
            self.ir("terminal")
            self.rail.hide()
            self.hb.hide()
            self.notebook.set_show_tabs(False)
            self.boton_salir.show()
            self.notif.hide()
            self.compose.show_all()
            self.fullscreen()
            self._refrescar_cabeceras_split()
            GLib.idle_add(self._enfocar_split if self.stack_terminal.get_visible_child_name() == "dividida"
                          else self._enfocar_terminal)
        else:
            self.unfullscreen()
            self.boton_salir.hide()
            self.hb.show_all()
            self.rail.show_all()
            self.rail.set_visible(bool(self.cfg.get("sidebar_visible", True)))
            self.notebook.set_show_tabs(True)
            self._refrescar_cabeceras_split()
            self.compose.show_all()
            self._refrescar_notificacion()
            GLib.timeout_add(80, self._enfocar_split if self.stack_terminal.get_visible_child_name() == "dividida"
                             else self._enfocar_terminal)

    def _tecla(self, _widget, evento):
        ctrl = bool(evento.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(evento.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(evento.state & Gdk.ModifierType.SHIFT_MASK)
        tecla = Gdk.keyval_name(evento.keyval) or ""
        if tecla == "F11" or (ctrl and shift and tecla.lower() == "f"):
            self.alternar_completo()
            return True
        if ctrl and shift and tecla.lower() == "t":
            self.ir("terminal")
            self.nueva_terminal()
            return True
        if ctrl and shift and tecla.lower() == "d":
            self.ir("terminal")
            self.alternar_dividida()
            return True
        if ctrl and tecla.lower() == "b":
            self.alternar_rail()
            return True
        if ctrl and shift and tecla.lower() == "w":
            actual = self._terminal_actual()
            if actual:
                self.cerrar_terminal(actual)
            return True
        if ctrl and tecla in ("Page_Up", "Page_Down"):
            paginas = self.notebook.get_n_pages()
            if paginas:
                actual = self.notebook.get_current_page()
                self.notebook.set_current_page((actual + (1 if tecla == "Page_Down" else -1)) % paginas)
                self._enfocar_terminal()
            return True
        if alt and tecla in ("1", "2", "3", "4", "5"):
            self.ir({"1": "terminal", "2": "tareas", "3": "ia", "4": "opencode",
                     "5": "equipos"}[tecla])
            return True
        if alt and tecla in ("Left", "Right"):
            paginas = self.notebook.get_n_pages()
            if paginas and self.vista == "terminal":
                actual = self.notebook.get_current_page()
                self.notebook.set_current_page((actual + (1 if tecla == "Right" else -1)) % paginas)
                self._enfocar_terminal()
                return True
        return False

    # ── tareas ───────────────────────────────────────────────
    def _vista_tareas(self) -> Gtk.Widget:
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        caja.set_margin_start(26)
        caja.set_margin_end(26)
        caja.set_margin_top(20)
        caja.set_margin_bottom(18)

        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.tareas_resumen = Gtk.Label()
        self.tareas_resumen.set_xalign(0)
        con_estilo(self.tareas_resumen, "resumen")
        cab.pack_start(self.tareas_resumen, True, True, 0)
        self.ver_hechas = Gtk.CheckButton(label="Ver hechas")
        self.ver_hechas.connect("toggled", lambda *_: self.recargar_tareas())
        cab.pack_end(self.ver_hechas, False, False, 0)
        caja.pack_start(cab, False, False, 0)

        self.barra_total = Gtk.ProgressBar()
        self.barra_total.set_show_text(False)
        con_estilo(self.barra_total, "barra")
        caja.pack_start(self.barra_total, False, False, 0)

        composer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entrada_tarea = Gtk.Entry()
        self.entrada_tarea.set_placeholder_text("¿Qué hay que hacer?")
        self.entrada_tarea.set_hexpand(True)
        self.entrada_tarea.connect("activate", lambda *_: self.crear_tarea())
        self.entrada_tarea.connect("focus-in-event", self._recordar_editable)
        con_estilo(self.entrada_tarea, "entrada")
        composer.pack_start(self.entrada_tarea, True, True, 0)
        mic = icono_boton("audio-input-microphone-symbolic", "Dictar esta tarea")
        mic.connect("clicked", lambda *_: self.alternar_dictado(self.entrada_tarea))
        composer.pack_start(mic, False, False, 0)
        detalles = icono_boton("list-add-symbolic", "Nueva tarea con proyecto y nota")
        detalles.connect("clicked", lambda *_: self.dialogo_tarea(None))
        composer.pack_start(detalles, False, False, 0)
        anadir = Gtk.Button(label="Añadir")
        con_estilo(anadir, "primario")
        anadir.connect("clicked", lambda *_: self.crear_tarea())
        composer.pack_start(anadir, False, False, 0)
        caja.pack_start(composer, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.lista_tareas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(self.lista_tareas)
        caja.pack_start(scroll, True, True, 0)

        self.vacio_tareas = etiqueta("Nada pendiente. Escribe arriba o dicta lo siguiente.", "vacio")
        self.vacio_tareas.set_xalign(0.5)
        caja.pack_start(self.vacio_tareas, False, False, 0)
        return caja

    def crear_tarea(self):
        titulo = self.entrada_tarea.get_text().strip()
        if not titulo:
            return
        tarea = normalizar_tarea({"titulo": titulo})
        tarea["id"] = "ta" + uuid.uuid4().hex[:6]
        self.tareas.insert(0, tarea)
        guardar_tareas(self.tareas)
        self.entrada_tarea.set_text("")
        self.recargar_tareas()
        self.avisar("Anotado.")

    def recargar_tareas(self):
        if not hasattr(self, "lista_tareas"):
            return
        for hijo in self.lista_tareas.get_children():
            hijo.destroy()
        abiertas = [t for t in self.tareas if t.get("estado") != "hecha"]
        hechas = [t for t in self.tareas if t.get("estado") == "hecha"]
        abiertas.sort(key=lambda t: (t.get("estado") != "curso", -(t.get("actualizada") or 0)))
        hechas.sort(key=lambda t: -(t.get("actualizada") or 0))
        visibles = abiertas + (hechas if self.ver_hechas.get_active() else [])
        for tarea in visibles:
            self.lista_tareas.pack_start(self._fila_tarea(tarea), False, False, 0)
        self.lista_tareas.show_all()
        self.vacio_tareas.set_visible(not visibles)
        total = len(self.tareas)
        pct = (len(hechas) / total) if total else 0
        self.tareas_resumen.set_markup(
            f"<span size='x-large' weight='bold' foreground='{self.cfg['texto']}'>{len(abiertas)}</span>"
            f"<span foreground='{self.cfg['tenue']}'>&#160;abierta{'s' if len(abiertas) != 1 else ''}</span>"
            f"<span foreground='{self.cfg['borde']}'>&#160;&#160;·&#160;&#160;</span>"
            f"<span size='x-large' weight='bold' foreground='{self.cfg['acento']}'>{len(hechas)}</span>"
            f"<span foreground='{self.cfg['tenue']}'>&#160;cerrada{'s' if len(hechas) != 1 else ''}</span>")
        self.barra_total.set_fraction(pct)
        self._pintar_rail_tareas()
        self._refrescar_notificacion()

    def _fila_tarea(self, tarea: dict) -> Gtk.Widget:
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        con_estilo(fila, "tarjeta")
        if tarea.get("estado") == "curso":
            con_estilo(fila, "en-curso")

        check = Gtk.CheckButton()
        check.set_active(tarea.get("estado") == "hecha")
        check.set_valign(Gtk.Align.START)
        check.connect("toggled", lambda boton: self._tachar(tarea, boton.get_active()))
        fila.pack_start(check, False, False, 0)

        cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        linea = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        titulo = Gtk.Label()
        titulo.set_xalign(0)
        titulo.set_line_wrap(True)
        titulo.set_hexpand(True)
        texto = escapar(tarea.get("titulo", ""))
        if tarea.get("estado") == "hecha":
            titulo.set_markup(f"<span strikethrough='true' foreground='{self.cfg['tenue']}'>{texto}</span>")
        else:
            titulo.set_markup(f"<span weight='500'>{texto}</span>")
        con_estilo(titulo, "tarea-titulo")
        linea.pack_start(titulo, True, True, 0)
        if tarea.get("proyecto"):
            chip = Gtk.Label(label=tarea["proyecto"].upper())
            con_estilo(chip, "chip")
            chip.set_valign(Gtk.Align.START)
            linea.pack_end(chip, False, False, 0)
        if tarea.get("estado") != "hecha":
            continuar = Gtk.Button(label="Continuar")
            con_estilo(continuar, "continuar")
            continuar.set_tooltip_text("Avanzar el proceso y abrir el chat")
            continuar.connect("clicked", lambda *_: GLib.idle_add(self.continuar_tarea, tarea))
            linea.pack_end(continuar, False, False, 0)
            en_curso = tarea.get("estado") == "curso"
            boton_curso = icono_boton(
                "media-playback-pause-symbolic" if en_curso else "media-playback-start-symbolic",
                "Quitar de en curso" if en_curso else "Poner en curso")
            boton_curso.connect("clicked", lambda *_: self._cambiar_curso(tarea))
            linea.pack_end(boton_curso, False, False, 0)
        editar = icono_boton("document-edit-symbolic", "Editar tarea")
        editar.connect("clicked", lambda *_: self.dialogo_tarea(tarea))
        linea.pack_end(editar, False, False, 0)
        cuerpo.pack_start(linea, False, False, 0)

        if tarea.get("nota"):
            nota = Gtk.Label(label=tarea["nota"])
            nota.set_xalign(0)
            nota.set_line_wrap(True)
            con_estilo(nota, "nota")
            cuerpo.pack_start(nota, False, False, 0)

        pasos = tarea.get("pasos") or []
        if pasos:
            caja_pasos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            for indice, paso in enumerate(pasos):
                fila_paso = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
                chk = Gtk.CheckButton()
                chk.set_active(bool(paso.get("hecho")))
                chk.connect("toggled", lambda b, i=indice: self._tachar_paso(tarea, i, b.get_active()))
                texto_paso = Gtk.Label()
                texto_paso.set_xalign(0)
                texto_paso.set_line_wrap(True)
                if paso.get("hecho"):
                    texto_paso.set_markup(f"<span strikethrough='true' foreground='{self.cfg['tenue']}'>{escapar(paso.get('texto',''))}</span>")
                else:
                    texto_paso.set_markup(f"<span foreground='{self.cfg['texto']}'>{escapar(paso.get('texto',''))}</span>")
                fila_paso.pack_start(chk, False, False, 0)
                fila_paso.pack_start(texto_paso, True, True, 0)
                caja_pasos.pack_start(fila_paso, False, False, 0)
            cuerpo.pack_start(caja_pasos, False, False, 2)
            hechos = sum(1 for p in pasos if p.get("hecho"))
            linea_pasos = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            barra = Gtk.ProgressBar()
            barra.set_fraction(hechos / len(pasos))
            barra.set_show_text(False)
            barra.set_hexpand(True)
            con_estilo(barra, "barra")
            linea_pasos.pack_start(barra, True, True, 0)
            contador = etiqueta(f"{hechos}/{len(pasos)}", "contador")
            linea_pasos.pack_end(contador, False, False, 0)
            cuerpo.pack_start(linea_pasos, False, False, 0)
            siguiente = self._siguiente_paso(tarea)
            if tarea.get("estado") != "hecha":
                texto_siguiente = (f"Siguiente · {siguiente}" if siguiente
                                   else "Proceso listo para cerrar")
                cuerpo.pack_start(etiqueta(texto_siguiente, "siguiente"), False, False, 0)
        fila.pack_start(cuerpo, True, True, 0)
        return fila

    def _colocar_notificacion(self):
        if not hasattr(self, "notif"):
            return False
        if self.cfg.get("notif_movida"):
            x = int(self.cfg.get("notif_x", 14))
            y = int(self.cfg.get("notif_y", 14))
            self.notif.set_halign(Gtk.Align.START)
            self.notif.set_valign(Gtk.Align.START)
            self.notif.set_margin_start(x)
            self.notif.set_margin_top(y)
            self.notif.set_margin_bottom(0)
            self.notif.set_margin_end(0)
            GLib.idle_add(self._limitar_notificacion)
        else:
            ancho_rail = (int(self.cfg.get("sidebar", 230))
                          if self.rail.get_visible()
                          and self.cfg.get("sidebar_lado") != "derecha" else 0)
            self.notif.set_halign(Gtk.Align.START)
            self.notif.set_valign(Gtk.Align.END)
            self.notif.set_margin_start(14 + ancho_rail)
            self.notif.set_margin_bottom(14)
            self.notif.set_margin_top(0)
            self.notif.set_margin_end(0)
        return False

    def _limitar_notificacion(self):
        if not self.cfg.get("notif_movida") or not hasattr(self, "overlay_ventana"):
            return False
        ancho_ventana = self.overlay_ventana.get_allocated_width()
        alto_ventana = self.overlay_ventana.get_allocated_height()
        ancho = self.notif.get_allocated_width()
        alto = self.notif.get_allocated_height()
        if ancho <= 1:
            ancho = 300
        if alto <= 1:
            alto = 220
        x = max(6, min(int(self.cfg.get("notif_x", 14)), max(6, ancho_ventana - ancho - 6)))
        y = max(6, min(int(self.cfg.get("notif_y", 14)), max(6, alto_ventana - alto - 6)))
        self.notif.set_margin_start(x)
        self.notif.set_margin_top(y)
        self.cfg["notif_x"] = x
        self.cfg["notif_y"] = y
        return False

    def _posicion_notif(self) -> tuple[int, int]:
        try:
            x, y = self.notif.translate_coordinates(self.overlay_ventana, 0, 0)
            if x is not None and y is not None and x >= 0 and y >= 0:
                return int(x), int(y)
        except Exception:
            pass
        if self.cfg.get("notif_movida"):
            return int(self.cfg.get("notif_x", 14)), int(self.cfg.get("notif_y", 14))
        ancho_rail = (int(self.cfg.get("sidebar", 230))
                      if self.rail.get_visible() and self.cfg.get("sidebar_lado") != "derecha"
                      else 0)
        alto_ventana = self.overlay_ventana.get_allocated_height()
        alto = self.notif.get_allocated_height()
        if alto <= 1:
            alto = self.notif.get_preferred_height()[1]
        return 14 + ancho_rail, max(6, alto_ventana - alto - 14)

    def _notif_press(self, _widget, evento):
        if evento.button != 1:
            return False
        x0, y0 = self._posicion_notif()
        ancho = max(1, self.notif.get_allocated_width())
        alto = max(1, self.notif.get_allocated_height())
        self._notif_arrastre = (evento.x_root, evento.y_root, x0, y0, ancho, alto)
        self.notif.set_halign(Gtk.Align.START)
        self.notif.set_valign(Gtk.Align.START)
        self.notif.set_margin_start(x0)
        self.notif.set_margin_top(y0)
        self.notif.set_margin_bottom(0)
        self.notif.set_margin_end(0)
        return True

    def _notif_motion(self, _widget, evento):
        if not self._notif_arrastre:
            return False
        x0, y0, ax, ay, ancho, alto = self._notif_arrastre
        ancho_ventana = self.overlay_ventana.get_allocated_width()
        alto_ventana = self.overlay_ventana.get_allocated_height()
        x = max(6, min(ax + int(evento.x_root - x0), max(6, ancho_ventana - ancho - 6)))
        y = max(6, min(ay + int(evento.y_root - y0), max(6, alto_ventana - alto - 6)))
        self.notif.set_margin_start(x)
        self.notif.set_margin_top(y)
        self.cfg["notif_x"] = x
        self.cfg["notif_y"] = y
        return True

    def _notif_release(self, _widget, _evento):
        if self._notif_arrastre:
            self.cfg["notif_movida"] = True
            guardar_config(self.cfg)
            self._notif_arrastre = None
        return True

    def ocultar_notificacion(self):
        self.notif_oculta = True
        self.notif.hide()

    def alternar_notificacion(self):
        if self.notif_oculta:
            self.notif_oculta = False
            self._refrescar_notificacion()
        else:
            self.ocultar_notificacion()

    def abrir_recordatorio(self):
        dialogo = Gtk.Dialog(title="Recordatorio", transient_for=self, modal=True)
        dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialogo.add_button("Programar", Gtk.ResponseType.OK)
        caja = dialogo.get_content_area()
        caja.set_spacing(8)
        caja.set_margin_start(18)
        caja.set_margin_end(18)
        caja.set_margin_top(14)
        caja.set_margin_bottom(10)
        caja.pack_start(Gtk.Label(label="Cerrar el aviso y volver a mostrarlo en:"), False, False, 0)
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        minutos = Gtk.SpinButton.new_with_range(1, 180, 1)
        minutos.set_value(float(self.cfg.get("recordatorio_min", 5)))
        fila.pack_start(minutos, False, False, 0)
        fila.pack_start(Gtk.Label(label="minutos"), False, False, 0)
        caja.pack_start(fila, False, False, 0)
        caja.show_all()
        if dialogo.run() == Gtk.ResponseType.OK:
            valor = int(minutos.get_value())
            dialogo.destroy()
            self.programar_recordatorio(valor)
        else:
            dialogo.destroy()

    def programar_recordatorio(self, minutos: int):
        minutos = max(1, int(minutos))
        if self._recordatorio_id is not None:
            GLib.source_remove(self._recordatorio_id)
            self._recordatorio_id = None
        self.cfg["recordatorio_min"] = minutos
        guardar_config(self.cfg)
        self.notif_oculta = True
        self.notif.hide()
        self._recordatorio_id = GLib.timeout_add_seconds(
            minutos * 60, self._disparar_recordatorio)
        self.avisar(f"Recordatorio en {minutos} min.")

    def _disparar_recordatorio(self):
        self._recordatorio_id = None
        self.notif_oculta = False
        if self.completo:
            self.alternar_completo(False)
        self._refrescar_notificacion()
        self.present()
        if shutil.which("notify-send"):
            try:
                subprocess.Popen(["notify-send", "Timón", "Recordatorio de tareas"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
        self.avisar("Recordatorio: aquí está el aviso de nuevo.")
        return False

    def _refrescar_notificacion(self):
        if not hasattr(self, "notif"):
            return True
        if self.completo or self.notif_oculta:
            self.notif.hide()
            return True
        decisiones = cargar_decisiones()
        if not decisiones:
            self.notif.hide()
            self._notif_firma = None
            return True
        firma = tuple((d.get("id"), d.get("pregunta")) for d in decisiones)
        if firma == getattr(self, "_notif_firma", None) and self.notif.get_visible():
            return True  # nada nuevo: no se rehace (no borra lo que estás escribiendo)
        self._notif_firma = firma
        for hijo in self.notif_cuerpo.get_children():
            hijo.destroy()
        self.notif.show()
        cfg = self.cfg
        self.notif_titulo.set_markup(
            f"<span foreground='{cfg['acento']}'>TIMÓN</span>"
            f"<span foreground='{cfg['tenue']}'>  ·  {len(decisiones)} pregunta"
            f"{'s' if len(decisiones) != 1 else ''} de la IA</span>")

        decision = decisiones[0]
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        con_estilo(caja, "decision")
        pregunta = Gtk.Label(label=decision.get("pregunta", "¿Qué hago?"))
        pregunta.set_xalign(0)
        pregunta.set_line_wrap(True)
        pregunta.set_max_width_chars(34)
        con_estilo(pregunta, "decision-pregunta")
        caja.pack_start(pregunta, False, False, 0)
        opciones = decision.get("opciones") or []
        fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for opcion in opciones[:3]:
            boton = Gtk.Button(label=str(opcion))
            con_estilo(boton, "notif-opcion")
            boton.connect("clicked", lambda _b, d=decision, o=str(opcion):
                          self.responder_decision(d, o))
            fila.pack_start(boton, False, False, 0)
        abrir = Gtk.Button(label="Abrir")
        con_estilo(abrir, "notif-opcion")
        abrir.connect("clicked", lambda _b, d=decision: self.abrir_decision(d))
        fila.pack_end(abrir, False, False, 0)
        caja.pack_start(fila, False, False, 0)

        respuesta = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        entrada = Gtk.Entry()
        entrada.set_placeholder_text("Escribe o dicta tu respuesta · Enter envía")
        entrada.set_width_chars(10)
        entrada.set_hexpand(True)
        entrada.connect("focus-in-event", self._recordar_editable)
        entrada.connect("activate", lambda e, d=decision: self._responder_escrito(d, e.get_text()))
        con_estilo(entrada, "notif-entrada")
        respuesta.pack_start(entrada, True, True, 0)
        mic = icono_boton("audio-input-microphone-symbolic", "Dictar la respuesta")
        mic.set_margin_end(2)
        mic.connect("clicked", lambda *_: self.alternar_dictado(entrada))
        respuesta.pack_start(mic, False, False, 0)
        enviar = Gtk.Button(label="Enviar")
        con_estilo(enviar, "notif-opcion")
        enviar.connect("clicked", lambda *_: self._responder_escrito(decision, entrada.get_text()))
        respuesta.pack_start(enviar, False, False, 0)
        caja.pack_start(respuesta, False, False, 0)
        self.notif_cuerpo.pack_start(caja, False, False, 0)

        self.notif.show_all()
        return True

    def _responder_escrito(self, decision: dict, texto: str):
        texto = (texto or "").strip()
        if not texto:
            return
        self.responder_decision(decision, texto)

    def abrir_decision(self, decision: dict):
        # Se da por atendida: el aviso desaparece y no vuelve a salir.
        decisiones = cargar_todas_decisiones()
        for guardada in decisiones:
            if guardada.get("id") == decision.get("id"):
                guardada["atendida"] = ahora()
                break
        guardar_decisiones(decisiones)
        self._notif_firma = None
        self._refrescar_notificacion()
        vista = decision.get("vista") or "ia"
        self.ir(vista if vista in {"terminal", "tareas", "ia", "opencode"} else "ia")
        if vista == "ia" and hasattr(self, "ia_entrada"):
            pregunta = str(decision.get("pregunta", ""))[:90]
            self.ia_entrada.set_text(f"Sobre «{pregunta}»: ")
            self.ia_entrada.grab_focus()
            self.ia_entrada.set_position(-1)

    def responder_decision(self, decision: dict, opcion: str):
        decisiones = cargar_todas_decisiones()
        for guardada in decisiones:
            if guardada.get("id") == decision.get("id"):
                guardada["respuesta"] = opcion
                guardada["respondida_en"] = ahora()
                break
        guardar_decisiones(decisiones)
        self.avisar(f"Respuesta: {opcion}")
        if decision.get("origen") == "ia":
            self.enviar_ia(texto=f"Respuesta: {opcion}")
        GLib.idle_add(self._refrescar_notificacion)

    def registrar_decision_ia(self, texto: str):
        resultado = extraer_decision(texto)
        if not resultado:
            return
        pregunta, opciones = resultado
        existentes = cargar_decisiones()
        if any(d.get("pregunta") == pregunta for d in existentes):
            return
        decisiones = cargar_todas_decisiones()
        decisiones.append({
            "id": "d" + uuid.uuid4().hex[:6],
            "pregunta": pregunta,
            "opciones": opciones,
            "vista": "ia",
            "origen": "ia",
            "creada": ahora(),
        })
        guardar_decisiones(decisiones)
        self._refrescar_notificacion()

    def _tachar_paso(self, tarea: dict, indice: int, hecho: bool):
        try:
            tarea["pasos"][indice]["hecho"] = bool(hecho)
            tarea["actualizada"] = ahora()
            guardar_tareas(self.tareas)
            self.recargar_tareas()
        except (IndexError, KeyError):
            pass

    def _siguiente_paso(self, tarea: dict):
        for paso in tarea.get("pasos") or []:
            if not paso.get("hecho"):
                return paso.get("texto")
        return None

    def _prompt_proceso(self, tarea: dict, completado: str | None, siguiente: str | None) -> str:
        partes = [f"Proceso: {tarea.get('titulo', '')}"]
        if tarea.get("proyecto"):
            partes.append(f"Proyecto: {tarea['proyecto']}")
        if tarea.get("nota"):
            partes.append(f"Contexto: {tarea['nota']}")
        if completado:
            partes.append(f"Acabo de completar: {completado}")
        if siguiente:
            partes.append(f"Siguiente paso: {siguiente}")
            partes.append("Recomiéndame cómo ejecutarlo y qué cambiar exactamente. "
                          "Si es una decisión, dame opciones numeradas.")
        else:
            partes.append("El proceso está completo. Resúmeme el resultado y "
                          "recomiéndame el siguiente paso.")
        return "\n".join(partes)

    def continuar_tarea(self, tarea: dict):
        if tarea.get("estado") == "hecha":
            return
        pasos = tarea.get("pasos") or []
        actual = next((p for p in pasos if not p.get("hecho")), None)
        if pasos and actual is None:
            tarea["estado"] = "hecha"
            tarea["hecha_en"] = ahora()
            tarea["actualizada"] = ahora()
            guardar_tareas(self.tareas)
            self.recargar_tareas()
            self.avisar("Proceso completado.")
            self._abrir_chat_proceso(tarea, self._prompt_proceso(tarea, None, None))
            return
        if actual is not None:
            completado = actual.get("texto")
            actual["hecho"] = True
            tarea["estado"] = "curso"
            tarea["actualizada"] = ahora()
            siguiente = self._siguiente_paso(tarea)
            if siguiente is None:
                tarea["estado"] = "hecha"
                tarea["hecha_en"] = ahora()
                self.avisar("Proceso completado.")
            else:
                self.avisar(f"Siguiente · {siguiente}")
            guardar_tareas(self.tareas)
            self.recargar_tareas()
            prompt = self._prompt_proceso(tarea, completado, siguiente)
        else:
            tarea["estado"] = "curso"
            tarea["actualizada"] = ahora()
            guardar_tareas(self.tareas)
            self.recargar_tareas()
            prompt = (f"Tarea: {tarea.get('titulo', '')}\n"
                      + (f"Proyecto: {tarea['proyecto']}\n" if tarea.get("proyecto") else "")
                      + "No tiene pasos definidos. Propón un proceso con pasos concretos "
                        "y recomiéndame por dónde empezar.")
        self._abrir_chat_proceso(tarea, prompt)

    def _abrir_chat_proceso(self, tarea: dict, prompt: str):
        destino = tarea.get("continuar_en", "ia")
        if destino == "opencode":
            base = str(OPENCODE_BIN) if OPENCODE_BIN.exists() else "opencode"
            argv = [base]
            modelo_local = self.cfg.get("modelo_ia", "")
            if modelo_local:
                argv += ["--model", f"ollama/{modelo_local}"]
            argv += ["--prompt", prompt]
            self.ir("terminal")
            self.nueva_terminal("Proceso · " + tarea.get("titulo", "")[:18], str(CASA), argv)
        elif destino == "terminal":
            self.ir("terminal")
            self.nueva_terminal("Proceso · " + tarea.get("titulo", "")[:18], str(CASA))
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(prompt, -1)
            self.avisar("Prompt copiado. Pégalo en la terminal para continuar.")
        else:
            self.ir("ia")
            self.enviar_ia(texto=prompt)

    def _cambiar_curso(self, tarea: dict):
        tarea["estado"] = "pendiente" if tarea.get("estado") == "curso" else "curso"
        tarea["actualizada"] = ahora()
        guardar_tareas(self.tareas)
        self.recargar_tareas()

    def _tachar(self, tarea: dict, hecha: bool):
        tarea["estado"] = "hecha" if hecha else "pendiente"
        tarea["hecha_en"] = ahora() if hecha else None
        tarea["actualizada"] = ahora()
        guardar_tareas(self.tareas)
        self.recargar_tareas()

    def dialogo_tarea(self, tarea: dict | None):
        dialogo = Gtk.Dialog(title="Editar tarea" if tarea else "Nueva tarea",
                             transient_for=self, modal=True)
        dialogo.set_default_size(540, 520)
        dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        guardar = dialogo.add_button("Guardar", Gtk.ResponseType.OK)
        caja = dialogo.get_content_area()
        caja.set_spacing(9)
        caja.set_margin_start(18)
        caja.set_margin_end(18)
        caja.set_margin_top(14)
        caja.set_margin_bottom(10)

        def campo(rotulo, valor=""):
            lbl = etiqueta(rotulo, "rotulo")
            caja.pack_start(lbl, False, False, 0)
            entrada = Gtk.Entry()
            entrada.set_text(valor)
            entrada.connect("focus-in-event", self._recordar_editable)
            caja.pack_start(entrada, False, False, 0)
            return entrada

        titulo = campo("Título", tarea.get("titulo", "") if tarea else "")
        proyecto = campo("Proyecto", tarea.get("proyecto", "") if tarea else "")
        lbl_nota = etiqueta("Nota", "rotulo")
        caja.pack_start(lbl_nota, False, False, 0)
        nota = Gtk.TextView()
        nota.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        nota.set_size_request(-1, 64)
        if tarea:
            nota.get_buffer().set_text(tarea.get("nota", ""))
        nota.connect("focus-in-event", self._recordar_editable)
        marco = Gtk.Frame()
        marco.add(nota)
        caja.pack_start(marco, False, False, 0)

        lbl_destino = etiqueta("Continuar en", "rotulo")
        caja.pack_start(lbl_destino, False, False, 4)
        destino = Gtk.ComboBoxText()
        destino.append("ia", "IA local (recomendaciones)")
        destino.append("opencode", "OpenCode (ejecuta cambios)")
        destino.append("terminal", "Terminal (copiar el prompt)")
        destino.set_active_id((tarea or {}).get("continuar_en", "ia"))
        caja.pack_start(destino, False, False, 0)

        caja.pack_start(etiqueta("Pasos", "rotulo"), False, False, 4)
        caja_pasos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        caja.pack_start(caja_pasos, False, False, 0)
        filas_pasos: list[dict] = []

        def anadir_fila(texto="", hecho=False):
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            check = Gtk.CheckButton()
            check.set_active(hecho)
            entrada = Gtk.Entry()
            entrada.set_text(texto)
            entrada.set_hexpand(True)
            quitar = icono_boton("edit-delete-symbolic", "Quitar paso")
            fila.pack_start(check, False, False, 0)
            fila.pack_start(entrada, True, True, 0)
            fila.pack_end(quitar, False, False, 0)
            caja_pasos.pack_start(fila, False, False, 0)
            fila.show_all()
            registro = {"fila": fila, "check": check, "entrada": entrada}
            filas_pasos.append(registro)
            quitar.connect("clicked", lambda *_: (caja_pasos.remove(fila), filas_pasos.remove(registro)))

        for paso in (tarea.get("pasos") or []) if tarea else []:
            anadir_fila(paso.get("texto", ""), bool(paso.get("hecho")))

        nuevo_paso = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        entrada_paso = Gtk.Entry()
        entrada_paso.set_placeholder_text("Nuevo paso…")
        boton_paso = Gtk.Button(label="+")
        boton_paso.set_tooltip_text("Añadir paso")
        nuevo_paso.pack_start(entrada_paso, True, True, 0)
        nuevo_paso.pack_start(boton_paso, False, False, 0)
        caja.pack_start(nuevo_paso, False, False, 0)

        def agregar_paso(*_):
            texto = entrada_paso.get_text().strip()
            if texto:
                anadir_fila(texto)
                entrada_paso.set_text("")
        boton_paso.connect("clicked", agregar_paso)
        entrada_paso.connect("activate", agregar_paso)

        def validar(*_):
            guardar.set_sensitive(bool(titulo.get_text().strip()))
        titulo.connect("changed", validar)
        validar()

        if tarea:
            borrar = dialogo.add_button("Borrar", Gtk.ResponseType.REJECT)
            con_estilo(borrar, "peligro")

        caja.show_all()
        respuesta = dialogo.run()
        if respuesta == Gtk.ResponseType.REJECT and tarea:
            confirmar = Gtk.MessageDialog(transient_for=dialogo, modal=True,
                                          message_type=Gtk.MessageType.QUESTION,
                                          buttons=Gtk.ButtonsType.YES_NO,
                                          text=f"¿Borrar «{tarea.get('titulo')}»?")
            if confirmar.run() == Gtk.ResponseType.YES:
                self.tareas = [t for t in self.tareas if t.get("id") != tarea.get("id")]
                guardar_tareas(self.tareas)
                self.recargar_tareas()
                self.avisar("Tarea borrada.")
            confirmar.destroy()
        elif respuesta == Gtk.ResponseType.OK:
            datos = {
                "titulo": titulo.get_text().strip(),
                "proyecto": proyecto.get_text().strip(),
                "nota": nota.get_buffer().get_text(
                    nota.get_buffer().get_start_iter(),
                    nota.get_buffer().get_end_iter(), True).strip(),
                "pasos": [{"texto": f["entrada"].get_text().strip(), "hecho": f["check"].get_active()}
                          for f in filas_pasos if f["entrada"].get_text().strip()],
                "continuar_en": destino.get_active_id() or "ia",
            }
            if not datos["titulo"]:
                self.avisar("La tarea necesita un título.", malo=True)
            else:
                if tarea:
                    tarea.update(normalizar_tarea(datos, tarea))
                else:
                    nueva = normalizar_tarea(datos)
                    nueva["id"] = "ta" + uuid.uuid4().hex[:6]
                    self.tareas.insert(0, nueva)
                guardar_tareas(self.tareas)
                self.recargar_tareas()
                self.avisar("Guardado.")
        dialogo.destroy()

    # ── IA ──────────────────────────────────────────────────
    def _vista_ia(self) -> Gtk.Widget:
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caja.set_margin_start(24)
        caja.set_margin_end(24)
        caja.set_margin_top(16)
        caja.set_margin_bottom(16)

        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        barra.pack_start(etiqueta("Modelo local", "rotulo"), False, False, 0)
        self.combo_modelos = Gtk.ComboBoxText()
        self.combo_modelos.set_size_request(300, -1)
        self.combo_modelos.connect("changed", lambda c: self._guardar_modelo(c.get_active_text()))
        barra.pack_start(self.combo_modelos, False, False, 0)
        refrescar = icono_boton("view-refresh-symbolic", "Recargar modelos")
        refrescar.connect("clicked", lambda *_: self.cargar_modelos())
        barra.pack_start(refrescar, False, False, 0)
        self.modo_tareas = Gtk.CheckButton(label="Modo tareas")
        self.modo_tareas.set_active(bool(self.cfg.get("modo_tareas", True)))
        self.modo_tareas.set_tooltip_text("La IA puede proponer comandos y archivos; tú confirmas")
        self.modo_tareas.connect("toggled", self._cambiar_modo_tareas)
        barra.pack_start(self.modo_tareas, False, False, 0)
        limpiar = Gtk.Button(label="Limpiar")
        limpiar.connect("clicked", lambda *_: self.limpiar_ia())
        barra.pack_end(limpiar, False, False, 0)
        self.ia_estado = etiqueta("", "contador")
        barra.pack_end(self.ia_estado, False, False, 0)
        caja.pack_start(barra, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.ia_texto = Gtk.TextView()
        self.ia_texto.set_editable(False)
        self.ia_texto.set_cursor_visible(False)
        self.ia_texto.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.ia_texto.set_left_margin(10)
        self.ia_texto.set_right_margin(10)
        self.ia_texto.set_top_margin(8)
        self.ia_texto.set_bottom_margin(8)
        self.ia_buffer = self.ia_texto.get_buffer()
        self.ia_buffer.create_tag("quien", foreground="#c19a5b", weight=Pango.Weight.BOLD)
        self.ia_buffer.create_tag("texto", foreground="#efe3d0")
        self.ia_buffer.create_tag("tenue", foreground="#a08a73")
        self.ia_buffer.create_tag("salida", foreground="#c7b9a6", family="JetBrains Mono")
        con_estilo(self.ia_texto, "chat")
        scroll.add(self.ia_texto)
        caja.pack_start(scroll, True, True, 0)
        self.ia_mostrar_vacio()

        self.accion_caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        con_estilo(self.accion_caja, "accion-caja")
        self.accion_titulo = Gtk.Label()
        self.accion_titulo.set_xalign(0)
        con_estilo(self.accion_titulo, "accion-titulo")
        self.accion_detalle = Gtk.TextView()
        self.accion_detalle.set_editable(False)
        self.accion_detalle.set_cursor_visible(False)
        self.accion_detalle.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.accion_detalle.set_size_request(-1, 92)
        con_estilo(self.accion_detalle, "accion-detalle")
        self.accion_scroll = Gtk.ScrolledWindow()
        self.accion_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.accion_scroll.add(self.accion_detalle)
        botones = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.accion_ejecutar = Gtk.Button(label="Ejecutar")
        con_estilo(self.accion_ejecutar, "primario")
        self.accion_ejecutar.connect("clicked", lambda *_: self.ejecutar_accion())
        self.accion_cancelar = Gtk.Button(label="Cancelar")
        self.accion_cancelar.connect("clicked", lambda *_: self.cancelar_accion())
        botones.pack_start(self.accion_ejecutar, False, False, 0)
        botones.pack_start(self.accion_cancelar, False, False, 0)
        self.accion_caja.pack_start(self.accion_titulo, False, False, 0)
        self.accion_caja.pack_start(self.accion_scroll, False, False, 0)
        self.accion_caja.pack_start(botones, False, False, 0)
        self.accion_reveal = Gtk.Revealer()
        self.accion_reveal.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        self.accion_reveal.set_transition_duration(160)
        self.accion_reveal.add(self.accion_caja)
        self.accion_reveal.set_reveal_child(False)
        caja.pack_start(self.accion_reveal, False, False, 0)

        acciones = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.boton_ia_tareas = Gtk.Button(label="Añadir viñetas como tareas")
        self.boton_ia_tareas.set_no_show_all(True)
        self.boton_ia_tareas.connect("clicked", lambda *_: self.tareas_desde_ia())
        acciones.pack_start(self.boton_ia_tareas, False, False, 0)
        caja.pack_start(acciones, False, False, 0)

        compose = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.ia_entrada = Gtk.Entry()
        self.ia_entrada.set_placeholder_text("Escribe o dicta… (Enter envía)")
        self.ia_entrada.set_hexpand(True)
        self.ia_entrada.connect("focus-in-event", self._recordar_editable)
        self.ia_entrada.connect("activate", lambda *_: self.enviar_ia())
        con_estilo(self.ia_entrada, "entrada")
        compose.pack_start(self.ia_entrada, True, True, 0)
        mic = icono_boton("audio-input-microphone-symbolic", "Dictar mensaje")
        mic.connect("clicked", lambda *_: self.alternar_dictado(self.ia_entrada))
        compose.pack_start(mic, False, False, 0)
        enviar = Gtk.Button(label="Enviar")
        con_estilo(enviar, "primario")
        enviar.connect("clicked", lambda *_: self.enviar_ia())
        compose.pack_start(enviar, False, False, 0)
        caja.pack_start(compose, False, False, 0)
        return caja

    def ia_mostrar_vacio(self):
        self.ia_buffer.set_text("")
        self.ia_buffer.insert_with_tags_by_name(self.ia_buffer.get_end_iter(), "Pregúntale lo que sea\n", "quien")
        self.ia_buffer.insert_with_tags_by_name(
            self.ia_buffer.get_end_iter(),
            "Corre en tu equipo con Ollama. Si responde con viñetas, puedes convertirlas en tareas.\n", "tenue")

    def ia_insertar(self, texto: str, tag: str):
        self.ia_buffer.insert_with_tags_by_name(self.ia_buffer.get_end_iter(), texto, tag)
        final = self.ia_buffer.get_end_iter()
        self.ia_texto.scroll_to_iter(final, 0.0, False, 0, 0)

    def limpiar_ia(self):
        self.historial_ia.clear()
        self.ia_actual = ""
        self.boton_ia_tareas.hide()
        self.ia_mostrar_vacio()

    def cargar_modelos(self):
        def trabajo():
            modelos = modelos_ollama()
            GLib.idle_add(self._pintar_modelos, modelos)
        threading.Thread(target=trabajo, daemon=True).start()

    def _guardar_modelo(self, modelo):
        if modelo and modelo != "Sin modelos":
            self.cfg["modelo_ia"] = modelo
            guardar_config(self.cfg)

    def _cambiar_modo_tareas(self, boton):
        self.cfg["modo_tareas"] = bool(boton.get_active())
        guardar_config(self.cfg)

    def _pintar_modelos(self, modelos):
        actual = self.combo_modelos.get_active_text()
        self.combo_modelos.remove_all()
        for modelo in modelos:
            self.combo_modelos.append_text(modelo)
        if modelos:
            preferido = self.cfg.get("modelo_ia")
            if preferido in modelos:
                elegido = preferido
            else:
                candidatos = [m for m in modelos
                              if "deepseek" in m.lower() and ("abliter" in m.lower() or "r1" in m.lower())]
                if candidatos:
                    elegido = candidatos[0]
                elif actual in modelos:
                    elegido = actual
                else:
                    elegido = modelos[0]
            self.combo_modelos.set_active(modelos.index(elegido))
            self.ia_estado.set_text(f"Ollama · {len(modelos)} modelo{'s' if len(modelos) != 1 else ''}")
        else:
            self.combo_modelos.append_text("Sin modelos")
            self.combo_modelos.set_active(0)
            self.ia_estado.set_text("Ollama no responde")
        return False

    def enviar_ia(self, texto: str | None = None):
        if texto is None:
            texto = self.ia_entrada.get_text().strip()
        else:
            texto = str(texto).strip()
        if not texto:
            return
        modelo = self.combo_modelos.get_active_text()
        if not modelo or modelo == "Sin modelos":
            self.avisar("No hay modelos locales. Arranca Ollama y recarga.", malo=True)
            return
        self.ia_entrada.set_text("")
        self.accion_actual = None
        self.accion_reveal.set_reveal_child(False)
        self.historial_ia.append({"rol": "yo", "texto": texto})
        self.ia_insertar("\nTú\n", "quien")
        self.ia_insertar(texto + "\n", "texto")
        self.ia_insertar("Timón\n", "quien")
        self.ia_actual = ""
        self.boton_ia_tareas.hide()
        self.ia_estado.set_text("Pensando…")
        historial = self.historial_ia[-12:]
        modo = bool(self.modo_tareas.get_active())
        threading.Thread(target=self._hilo_ia, args=(modelo, historial, modo), daemon=True).start()

    def _hilo_ia(self, modelo: str, historial: list[dict], modo: bool = False):
        mensajes = [{"role": "system", "content": SISTEMA_TAREAS if modo else SISTEMA_IA}]
        for turno in historial:
            mensajes.append({"role": "assistant" if turno["rol"] == "ia" else "user",
                             "content": turno["texto"]})
        datos = json.dumps({"model": modelo, "messages": mensajes, "stream": True,
                            "options": {"temperature": 0.4}}).encode("utf-8")
        peticion = urllib.request.Request(OLLAMA + "/api/chat", data=datos,
                                          headers={"Content-Type": "application/json"},
                                          method="POST")
        acumulado = []
        try:
            with urllib.request.urlopen(peticion, timeout=600) as respuesta:
                for linea in respuesta:
                    linea = linea.strip()
                    if not linea:
                        continue
                    try:
                        trozo = json.loads(linea.decode("utf-8"))
                    except Exception:
                        continue
                    texto = (trozo.get("message") or {}).get("content") or ""
                    if texto:
                        acumulado.append(texto)
                        GLib.idle_add(self._ia_trozo, texto)
                    if trozo.get("done"):
                        break
            final = "".join(acumulado).strip() or "No obtuve respuesta."
            GLib.idle_add(self._ia_fin, final)
        except Exception as error:
            GLib.idle_add(self._ia_fin, f"No pude hablar con Ollama: {error}", True)

    def _ia_trozo(self, texto):
        self.ia_insertar(texto, "texto")
        self.ia_actual += texto
        return False

    def _ia_fin(self, final, error=False):
        if error:
            self.ia_insertar("\n" + final + "\n", "tenue")
            self.ia_estado.set_text("Ollama no responde")
        else:
            if not self.ia_actual:
                self.ia_insertar(final, "texto")
            self.historial_ia.append({"rol": "ia", "texto": final})
            self.ia_actual = final
            viñetas = [l[2:].strip() for l in final.splitlines()
                       if re.match(r"^\s*[-*•]\s+", l)]
            if len(viñetas) >= 2:
                self.boton_ia_tareas.set_label(f"Añadir {len(viñetas)} tareas")
                self.boton_ia_tareas.show()
            accion = extraer_accion(final)
            if accion:
                self._mostrar_accion(accion)
                self.ia_estado.set_text("Acción propuesta · revisa y ejecuta")
            else:
                self.ia_estado.set_text("Listo · 127.0.0.1")
                self.registrar_decision_ia(final)
        self.ia_insertar("\n", "texto")
        return False

    def _mostrar_accion(self, accion: dict):
        self.accion_actual = accion
        tipo = accion.get("tipo")
        acento = self.cfg["acento"]
        if tipo == "comando":
            comando = str(accion.get("comando", ""))
            cwd = str(accion.get("cwd") or CASA)
            detalle = (f"{accion.get('explicacion', '')}\n\n"
                       f"$ {comando}\n\ncwd: {cwd}")
            titulo = f"<span foreground='{acento}'>COMANDO PROPUESTO</span>"
        else:
            ruta = str(accion.get("ruta", ""))
            contenido = str(accion.get("contenido", ""))
            recorte = contenido[:700] + ("…" if len(contenido) > 700 else "")
            detalle = (f"{accion.get('explicacion', '')}\n\n"
                       f"Archivo: {ruta}\n\n{recorte}")
            titulo = f"<span foreground='{acento}'>ARCHIVO PROPUESTO</span>"
        self.accion_titulo.set_markup(titulo)
        self.accion_detalle.get_buffer().set_text(detalle)
        self.accion_caja.show_all()
        self.accion_reveal.set_reveal_child(True)
        self.avisar("La IA propone una acción. Revísala y pulsa Ejecutar.")

    def cancelar_accion(self):
        self.accion_actual = None
        self.accion_reveal.set_reveal_child(False)
        self.ia_insertar("\nAcción cancelada.\n", "tenue")

    def ejecutar_accion(self):
        if not self.accion_actual:
            return
        accion = self.accion_actual
        self.accion_actual = None
        self.accion_reveal.set_reveal_child(False)
        self.ia_estado.set_text("Ejecutando…")
        threading.Thread(target=self._hilo_accion, args=(accion,), daemon=True).start()

    def _hilo_accion(self, accion: dict):
        tipo = accion.get("tipo")
        try:
            if tipo == "comando":
                comando = str(accion.get("comando", ""))
                cwd = str(accion.get("cwd") or CASA)
                if not os.path.isdir(cwd):
                    cwd = str(CASA)
                proceso = subprocess.run(["bash", "-lc", comando], cwd=cwd,
                                         capture_output=True, text=True, errors="replace",
                                         timeout=300)
                salida = (proceso.stdout or "") + (proceso.stderr or "")
                salida = salida.strip() or "(sin salida)"
                if len(salida) > 8000:
                    salida = salida[:8000] + "\n… (recortado)"
                resultado = (f"Comando: {comando}\ncwd: {cwd}\n"
                             f"Código: {proceso.returncode}\n\n{salida}")
            elif tipo == "archivo":
                ruta = Path(str(accion.get("ruta", ""))).expanduser()
                if not ruta.is_absolute():
                    ruta = CASA / ruta
                contenido = str(accion.get("contenido", ""))
                ruta.parent.mkdir(parents=True, exist_ok=True)
                ruta.write_text(contenido, "utf-8")
                resultado = f"Archivo escrito: {ruta}\n{len(contenido)} caracteres."
            else:
                resultado = "Acción no reconocida."
        except subprocess.TimeoutExpired:
            resultado = "El comando tardó más de 5 minutos y se detuvo."
        except Exception as error:
            resultado = f"No pude ejecutar la acción: {error}"
        GLib.idle_add(self._accion_terminada, resultado)

    def _accion_terminada(self, resultado: str):
        self.ia_insertar("\nResultado\n", "quien")
        self.ia_insertar(resultado[:8000] + "\n", "salida")
        self.ia_estado.set_text("Listo · 127.0.0.1")
        self.avisar("Acción ejecutada.")
        if self.modo_tareas.get_active():
            prompt = ("Resultado de la acción:\n" + resultado[:8000]
                      + "\n\nSi hace falta otro paso, propone la siguiente acción. "
                        "Si el trabajo está terminado, resume el resultado.")
            self.enviar_ia(texto=prompt)
        return False

    def tareas_desde_ia(self):
        viñetas = [l[2:].strip() for l in self.ia_actual.splitlines()
                   if re.match(r"^\s*[-*•]\s+", l)]
        if not viñetas:
            return
        for titulo in viñetas:
            tarea = normalizar_tarea({"titulo": titulo, "proyecto": "IA"})
            tarea["id"] = "ta" + uuid.uuid4().hex[:6]
            self.tareas.insert(0, tarea)
        guardar_tareas(self.tareas)
        self.recargar_tareas()
        self.boton_ia_tareas.hide()
        self.avisar(f"{len(viñetas)} tareas añadidas.")

    # ── OpenCode ────────────────────────────────────────────
    def _vista_opencode(self) -> Gtk.Widget:
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caja.set_margin_start(24)
        caja.set_margin_end(24)
        caja.set_margin_top(16)
        caja.set_margin_bottom(16)
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        barra.pack_start(etiqueta("Tareas de OpenCode", "resumen"), True, True, 0)
        refrescar = icono_boton("view-refresh-symbolic", "Recargar sesiones")
        refrescar.connect("clicked", lambda *_: self.cargar_sesiones())
        barra.pack_end(refrescar, False, False, 0)
        nueva = Gtk.Button(label="Nueva sesión")
        con_estilo(nueva, "primario")
        nueva.connect("clicked", lambda *_: self._abrir_terminal_opencode(None))
        barra.pack_end(nueva, False, False, 0)
        caja.pack_start(barra, False, False, 0)
        self.opencode_estado = etiqueta("Leyendo sesiones…", "contador")
        caja.pack_start(self.opencode_estado, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.lista_sesiones = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(self.lista_sesiones)
        caja.pack_start(scroll, True, True, 0)
        return caja

    def _refrescar_sesiones(self):
        if getattr(self, "vista", "") == "opencode":
            self.cargar_sesiones()
        return True

    def cargar_sesiones(self):
        if not hasattr(self, "lista_sesiones"):
            return
        self.opencode_estado.set_text("Leyendo tareas de OpenCode…")

        def trabajo():
            ok, sesiones, error = sesiones_opencode()
            todos = todos_opencode()
            GLib.idle_add(self._pintar_sesiones, ok, sesiones, error, todos)
        threading.Thread(target=trabajo, daemon=True).start()

    def _ajustar_rail_tareas(self):
        if not hasattr(self, "rail_tareas"):
            return
        visible = (self._hay_terminadas and self.get_allocated_width() >= 900
                   and self.rail.get_visible())
        if visible:
            self.rail_tareas.show()
            for hijo in self.rail_tareas.get_children():
                hijo.show_all()
        else:
            self.rail_tareas.hide()

    def _releer_tareas(self, pintar_vista: bool = False):
        try:
            disco = leer_tareas()
        except Exception:
            disco = None
        if disco is not None:
            self.tareas = disco
        if pintar_vista and getattr(self, "vista", "") == "tareas":
            self.recargar_tareas()
        else:
            self._pintar_rail_tareas()

    def _pintar_rail_tareas(self):
        if not hasattr(self, "rail_tareas_lista"):
            return
        for hijo in self.rail_tareas_lista.get_children():
            hijo.destroy()
        hechas = [t for t in self.tareas if t.get("estado") == "hecha"]
        hechas.sort(key=lambda t: -((t.get("hecha_en") or t.get("actualizada") or 0)))
        self._hay_terminadas = bool(hechas)
        self.rail_tareas_titulo.set_markup(
            "<span foreground='#a08a73' size='small'>TERMINADAS</span>"
            + (f"<span foreground='#a08a73' size='small'> · {len(hechas)}</span>" if hechas else ""))
        if not hechas:
            self._ajustar_rail_tareas()
            return
        for tarea in hechas[:4]:
            fila = Gtk.Button()
            fila.set_relief(Gtk.ReliefStyle.NONE)
            con_estilo(fila, "rail-tarea")
            caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            punto = Gtk.Label()
            punto.set_markup("<span foreground='#9dc08b' size='small'>✓</span>")
            caja.pack_start(punto, False, False, 0)
            texto = Gtk.Label(label=tarea.get("titulo", ""))
            texto.set_xalign(0)
            texto.set_ellipsize(Pango.EllipsizeMode.END)
            texto.set_max_width_chars(16)
            caja.pack_start(texto, True, True, 0)
            cuando = relativo(tarea.get("hecha_en") or tarea.get("actualizada") or 0)
            if cuando:
                hora = Gtk.Label()
                hora.set_markup(f"<span foreground='{self.cfg['tenue']}' size='small'>"
                                f"{escapar(cuando)}</span>")
                caja.pack_end(hora, False, False, 0)
            fila.add(caja)
            pasos = tarea.get("pasos") or []
            detalle = f"{len(pasos)} paso{'s' if len(pasos) != 1 else ''}" if pasos else "sin pasos"
            fila.set_tooltip_text(f"{tarea.get('titulo', '')}\n"
                                  f"{tarea.get('proyecto') or 'sin proyecto'} · terminada {cuando}"
                                  f" · {detalle}\nClic para ver las tareas")
            fila.connect("clicked", lambda *_: self.ir("tareas"))
            self.rail_tareas_lista.pack_start(fila, False, False, 0)
        self.rail_tareas_lista.show_all()
        self._ajustar_rail_tareas()

    def _pintar_sesiones(self, ok, sesiones, error, todos=None):
        for hijo in self.lista_sesiones.get_children():
            hijo.destroy()
        if not ok:
            self.opencode_estado.set_text(error)
            return False
        todos = todos or {}
        self.sesiones = sesiones
        self.opencode_estado.set_text(f"{len(sesiones)} tareas/procesos")
        for sesion in sesiones:
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            con_estilo(fila, "tarjeta")
            cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            linea = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            titulo = Gtk.Label()
            titulo.set_xalign(0)
            titulo.set_line_wrap(True)
            titulo.set_hexpand(True)
            titulo.set_markup(f"<span weight='500'>{escapar(sesion['titulo'])}</span>")
            linea.pack_start(titulo, True, True, 0)
            estado = Gtk.Label(label="EN CURSO" if sesion.get("ocupada") else "TERMINADA")
            con_estilo(estado, "chip-tarea" if sesion.get("ocupada") else "chip-tenue")
            linea.pack_end(estado, False, False, 0)
            cuerpo.pack_start(linea, False, False, 0)
            carpeta = (sesion.get("carpeta") or "").replace(str(CASA), "~")
            meta = etiqueta(f"{carpeta}   ·   {relativo(sesion.get('actualizada', 0))}"
                            + (f"   ·   {sesion['modelo']}" if sesion.get("modelo") else ""), "nota")
            cuerpo.pack_start(meta, False, False, 0)
            lista_todos = todos.get(sesion["id"], [])
            if lista_todos:
                hechos = sum(1 for t in lista_todos if t["estado"] == "completed")
                actual = next((t["texto"] for t in lista_todos
                               if t["estado"] != "completed"), None)
                texto_tareas = f"Tareas {hechos}/{len(lista_todos)}"
                if actual:
                    texto_tareas += f" · siguiente: {actual[:60]}"
                tareas_lbl = etiqueta(texto_tareas, "nota")
                cuerpo.pack_start(tareas_lbl, False, False, 0)
            fila.pack_start(cuerpo, True, True, 0)
            abrir = Gtk.Button(label="Abrir")
            abrir.set_valign(Gtk.Align.CENTER)
            abrir.connect("clicked", lambda _b, s=sesion: self._abrir_terminal_opencode(s))
            fila.pack_end(abrir, False, False, 0)
            self.lista_sesiones.pack_start(fila, False, False, 0)
        self.lista_sesiones.show_all()
        return False

    def _abrir_terminal_opencode(self, sesion: dict | None):
        self.ir("terminal")
        if sesion:
            argv = [str(OPENCODE_BIN), "--session", sesion["id"]]
            if not OPENCODE_BIN.exists():
                argv = ["opencode", "--session", sesion["id"]]
            self.nueva_terminal(sesion["titulo"][:28], sesion.get("carpeta") or str(CASA), argv)
        else:
            argv = [str(OPENCODE_BIN)] if OPENCODE_BIN.exists() else ["opencode"]
            self.nueva_terminal("OpenCode", str(CASA), argv)

    # ── equipos por SSH ─────────────────────────────────────
    def _vista_equipos(self) -> Gtk.Widget:
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caja.set_margin_start(24)
        caja.set_margin_end(24)
        caja.set_margin_top(16)
        caja.set_margin_bottom(16)

        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.equipos_resumen = Gtk.Label()
        self.equipos_resumen.set_xalign(0)
        con_estilo(self.equipos_resumen, "resumen")
        barra.pack_start(self.equipos_resumen, True, True, 0)
        importar = Gtk.Button(label="Importar ~/.ssh/config")
        importar.set_tooltip_text("Trae los Host que ya usas en la terminal")
        importar.connect("clicked", lambda *_: self._importar_equipos())
        barra.pack_end(importar, False, False, 0)
        anadir = Gtk.Button(label="Añadir equipo")
        con_estilo(anadir, "primario")
        anadir.connect("clicked", lambda *_: self.dialogo_equipo(None))
        barra.pack_end(anadir, False, False, 0)
        caja.pack_start(barra, False, False, 0)

        ayuda = etiqueta(
            "Terminales y sesiones tmux en otras máquinas. Usa tus claves SSH: "
            "Timón no guarda contraseñas.", "nota")
        ayuda.set_line_wrap(True)
        caja.pack_start(ayuda, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.lista_equipos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll.add(self.lista_equipos)
        caja.pack_start(scroll, True, True, 0)

        self.equipos_vacio = etiqueta(
            "Aún no hay equipos. Añade uno o importa los de ~/.ssh/config.", "vacio")
        self.equipos_vacio.set_xalign(0.5)
        caja.pack_start(self.equipos_vacio, False, False, 0)
        self.recargar_equipos()
        return caja

    def recargar_equipos(self):
        if not hasattr(self, "lista_equipos"):
            return
        self.maquinas = leer_maquinas()
        for hijo in self.lista_equipos.get_children():
            hijo.destroy()
        for maquina in self.maquinas:
            self.lista_equipos.pack_start(self._tarjeta_equipo(maquina), False, False, 0)
        self.lista_equipos.show_all()
        self.equipos_vacio.set_visible(not self.maquinas)
        cuenta = len(self.maquinas)
        self.equipos_resumen.set_markup(
            f"<span size='x-large' weight='bold' foreground='{self.cfg['texto']}'>{cuenta}</span>"
            f"<span foreground='{self.cfg['tenue']}'>&#160;"
            f"{'equipo' if cuenta == 1 else 'equipos'}</span>"
            f"<span foreground='{self.cfg['borde']}'>&#160;&#160;·&#160;&#160;</span>"
            f"<span foreground='{self.cfg['tenue']}'>por SSH</span>")
        self._pintar_rail_equipos()

    def _destino_equipo(self, maquina: dict) -> str:
        usuario = maquina.get("usuario") or ""
        host = maquina.get("host", "")
        destino = f"{usuario}@{host}" if usuario else host
        puerto = maquina.get("puerto") or 22
        return f"{destino}:{puerto}" if int(puerto) != 22 else destino

    def _tarjeta_equipo(self, maquina: dict) -> Gtk.Widget:
        tarjeta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        con_estilo(tarjeta, "tarjeta")

        cab = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        nombre = Gtk.Label()
        nombre.set_xalign(0)
        nombre.set_markup(f"<span weight='600'>{escapar(maquina.get('nombre', ''))}</span>")
        cab.pack_start(nombre, False, False, 0)
        clave = maquina.get("clave") or ""
        detalle = self._destino_equipo(maquina)
        if clave:
            detalle += f"   ·   {clave.replace(str(CASA), '~')}"
        cab.pack_start(etiqueta(detalle, "nota"), True, True, 0)
        tarjeta.pack_start(cab, False, False, 0)

        acciones = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        terminal = Gtk.Button(label="Terminal")
        terminal.set_tooltip_text("Abrir una shell interactiva en este equipo")
        terminal.connect("clicked", lambda *_: self._abrir_ssh(maquina))
        acciones.pack_start(terminal, False, False, 0)

        sesiones_caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        ver = Gtk.Button(label="Sesiones tmux")
        ver.set_tooltip_text("Listar y abrir las sesiones tmux del equipo")
        ver.connect("clicked", lambda *_: self._cargar_tmux(maquina, sesiones_caja))
        acciones.pack_start(ver, False, False, 0)

        copiar = icono_boton("edit-copy-symbolic", "Copiar el comando ssh")
        copiar.connect("clicked", lambda *_: self._copiar_ssh(maquina))
        acciones.pack_start(copiar, False, False, 0)
        acciones.pack_start(Gtk.Box(), True, True, 0)
        editar = icono_boton("document-edit-symbolic", "Editar el equipo")
        editar.connect("clicked", lambda *_: self.dialogo_equipo(maquina))
        acciones.pack_end(editar, False, False, 0)
        quitar = icono_boton("edit-delete-symbolic", "Quitar el equipo de Timón")
        quitar.connect("clicked", lambda *_: self._quitar_equipo(maquina))
        acciones.pack_end(quitar, False, False, 0)
        tarjeta.pack_start(acciones, False, False, 0)

        nueva = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        entrada = Gtk.Entry()
        entrada.set_placeholder_text(f"Sesión tmux nueva (por defecto {nombre_tmux(maquina.get('nombre'))})")
        entrada.set_hexpand(True)
        entrada.connect("activate", lambda *_: self._abrir_tmux(
            maquina, entrada.get_text() or maquina.get("nombre")))
        abrir_tmux = Gtk.Button(label="Abrir tmux")
        abrir_tmux.set_tooltip_text("Crea la sesión si no existe y se engancha a ella")
        abrir_tmux.connect("clicked", lambda *_: self._abrir_tmux(
            maquina, entrada.get_text() or maquina.get("nombre")))
        nueva.pack_start(entrada, True, True, 0)
        nueva.pack_start(abrir_tmux, False, False, 0)
        tarjeta.pack_start(nueva, False, False, 0)

        tarjeta.pack_start(sesiones_caja, False, False, 0)
        return tarjeta

    def _abrir_ssh(self, maquina: dict, remoto: list[str] | None = None,
                   titulo: str | None = None):
        self.ir("terminal")
        argv = argv_ssh(maquina, remoto)
        nombre = titulo or f"SSH · {maquina.get('nombre', maquina.get('host', ''))}"
        self.nueva_terminal(nombre[:30], str(CASA), argv)
        self.avisar(f"Abriendo {self._destino_equipo(maquina)}…")

    def _abrir_tmux(self, maquina: dict, nombre: str):
        sesion = nombre_tmux(nombre)
        self._abrir_ssh(maquina, ["tmux", "new-session", "-A", "-s", sesion],
                        f"tmux · {sesion}")

    def _copiar_ssh(self, maquina: dict):
        comando = " ".join(shlex.quote(parte) for parte in argv_ssh(maquina))
        try:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(comando, -1)
            self.avisar("Comando ssh copiado.")
        except Exception as error:
            self.avisar(f"No pude copiar: {error}", malo=True)

    def _cargar_tmux(self, maquina: dict, caja: Gtk.Box):
        for hijo in caja.get_children():
            hijo.destroy()
        aviso = etiqueta("Consultando sesiones tmux…", "nota")
        caja.pack_start(aviso, False, False, 0)
        caja.show_all()
        argv = argv_ssh(maquina, ["tmux", "list-sessions", "-F",
                                  "#{session_name}\t#{session_attached}\t#{session_windows}"],
                        batch=True)

        def trabajo():
            try:
                resultado = subprocess.run(argv, capture_output=True, text=True, timeout=20)
                GLib.idle_add(self._pintar_tmux, caja, maquina, resultado.returncode,
                              resultado.stdout or "", resultado.stderr or "")
            except (OSError, subprocess.TimeoutExpired) as error:
                GLib.idle_add(self._pintar_tmux, caja, maquina, -1, "", str(error))
        threading.Thread(target=trabajo, daemon=True).start()

    def _pintar_tmux(self, caja: Gtk.Box, maquina: dict, codigo: int,
                     salida: str, error: str):
        if caja.get_parent() is None:
            return False
        for hijo in caja.get_children():
            hijo.destroy()
        if codigo != 0:
            mensaje = mensaje_ssh_error(error or salida)
            nota = etiqueta(mensaje, "nota")
            nota.set_line_wrap(True)
            caja.pack_start(nota, False, False, 0)
        else:
            sesiones = analizar_tmux(salida)
            if not sesiones:
                caja.pack_start(etiqueta(
                    "Sin sesiones tmux abiertas. Escribe un nombre arriba para crear una.",
                    "nota"), False, False, 0)
            for sesion in sesiones:
                fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                punto = Gtk.Label()
                punto.set_markup("<span foreground='#9dc08b'>●</span>"
                                 if sesion["adjunta"] else
                                 "<span foreground='#a08a73'>○</span>")
                fila.pack_start(punto, False, False, 0)
                titulo = Gtk.Label()
                titulo.set_xalign(0)
                titulo.set_markup(f"<span weight='500'>{escapar(sesion['nombre'])}</span>"
                                  f"<span foreground='{self.cfg['tenue']}'>"
                                  f"   {sesion['ventanas']} ventana"
                                  f"{'s' if sesion['ventanas'] != 1 else ''}"
                                  f"{' · en uso' if sesion['adjunta'] else ''}</span>")
                fila.pack_start(titulo, True, True, 0)
                abrir = Gtk.Button(label="Enganchar")
                abrir.connect("clicked", lambda _b, s=sesion: self._abrir_ssh(
                    maquina, ["tmux", "new-session", "-A", "-s", s["nombre"]],
                    f"tmux · {s['nombre']}"))
                fila.pack_end(abrir, False, False, 0)
                caja.pack_start(fila, False, False, 0)
        caja.show_all()
        return False

    def _importar_equipos(self):
        encontrados = hosts_ssh_config()
        if not encontrados:
            self.avisar("No hay Host usables en ~/.ssh/config.", malo=True)
            return
        equipos = leer_maquinas()
        existentes = {(m.get("host"), m.get("usuario", ""), int(m.get("puerto") or 22))
                      for m in equipos}
        nuevos = 0
        for dato in encontrados:
            llave = (dato.get("host"), dato.get("usuario", ""), int(dato.get("puerto") or 22))
            if llave in existentes:
                continue
            equipos.append(normalizar_maquina(dato))
            existentes.add(llave)
            nuevos += 1
        guardar_maquinas(equipos)
        self.recargar_equipos()
        self.avisar(f"Importados {nuevos} equipo{'s' if nuevos != 1 else ''}."
                    if nuevos else "Ya estaban todos los equipos del SSH config.")

    def _quitar_equipo(self, maquina: dict):
        confirmar = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"¿Quitar «{maquina.get('nombre')}» de Timón?")
        confirmar.format_secondary_text("No se toca nada en el equipo remoto ni tus claves SSH.")
        respuesta = confirmar.run()
        confirmar.destroy()
        if respuesta != Gtk.ResponseType.YES:
            return
        equipos = [m for m in leer_maquinas() if m.get("id") != maquina.get("id")]
        guardar_maquinas(equipos)
        self.recargar_equipos()
        self.avisar("Equipo quitado.")

    def dialogo_equipo(self, maquina: dict | None):
        dialogo = Gtk.Dialog(title="Editar equipo" if maquina else "Nuevo equipo",
                             transient_for=self, modal=True)
        dialogo.set_default_size(540, 460)
        dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        guardar = dialogo.add_button("Guardar", Gtk.ResponseType.OK)
        caja = dialogo.get_content_area()
        caja.set_spacing(8)
        caja.set_margin_start(18)
        caja.set_margin_end(18)
        caja.set_margin_top(12)
        caja.set_margin_bottom(8)

        configurados = hosts_ssh_config()
        if configurados:
            caja.pack_start(etiqueta("Copiar de ~/.ssh/config", "rotulo"), False, False, 0)
            combo = Gtk.ComboBoxText()
            combo.append("", "— elegir un Host —")
            for indice, equipo in enumerate(configurados):
                combo.append(str(indice), f"{equipo['nombre']} · {equipo['host']}")
            combo.set_active(0)
            caja.pack_start(combo, False, False, 0)
        else:
            combo = None

        def campo(rotulo, valor="", placeholder=""):
            caja.pack_start(etiqueta(rotulo, "rotulo"), False, False, 0)
            entrada = Gtk.Entry()
            entrada.set_text(valor)
            if placeholder:
                entrada.set_placeholder_text(placeholder)
            entrada.connect("focus-in-event", self._recordar_editable)
            caja.pack_start(entrada, False, False, 0)
            return entrada

        base = maquina or {}
        nombre = campo("Nombre", base.get("nombre", ""), "Mi servidor")
        host = campo("Host o IP", base.get("host", ""), "198.199.85.147")
        usuario = campo("Usuario", base.get("usuario", ""), "root")
        puerto = campo("Puerto", str(base.get("puerto", 22) or 22), "22")
        clave = campo("Clave privada (opcional)", base.get("clave", ""),
                      "~/.ssh/id_ed25519")

        if combo is not None:
            def prefill(*_):
                indice = combo.get_active_id()
                if not indice:
                    return
                dato = configurados[int(indice)]
                nombre.set_text(dato.get("nombre", ""))
                host.set_text(dato.get("host", ""))
                usuario.set_text(dato.get("usuario", ""))
                puerto.set_text(str(dato.get("puerto", 22)))
                clave.set_text(dato.get("clave", ""))
            combo.connect("changed", prefill)

        prueba = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        probar = Gtk.Button(label="Probar conexión")
        estado_prueba = etiqueta("Usa tu agente SSH; si pide contraseña, abre la terminal.", "nota")
        estado_prueba.set_line_wrap(True)
        prueba.pack_start(probar, False, False, 0)
        prueba.pack_start(estado_prueba, True, True, 0)
        caja.pack_start(prueba, False, False, 4)

        def probar_conexion(*_):
            try:
                dato = normalizar_maquina({
                    "nombre": nombre.get_text(), "host": host.get_text(),
                    "usuario": usuario.get_text(), "puerto": puerto.get_text(),
                    "clave": clave.get_text()}, base)
            except ValueError as error:
                estado_prueba.set_text(str(error))
                return
            estado_prueba.set_text("Probando…")
            argv = argv_ssh(dato, ["true"], batch=True)

            def trabajo():
                try:
                    resultado = subprocess.run(argv, capture_output=True, text=True, timeout=20)
                    if resultado.returncode == 0:
                        mensaje = "Conexión correcta."
                    else:
                        lineas = (resultado.stderr or resultado.stdout or "").strip().splitlines()
                        mensaje = lineas[-1] if lineas else f"Falló (código {resultado.returncode})."
                except (OSError, subprocess.TimeoutExpired) as error:
                    mensaje = str(error)
                GLib.idle_add(estado_prueba.set_text, mensaje)
            threading.Thread(target=trabajo, daemon=True).start()

        probar.connect("clicked", probar_conexion)

        def validar(*_):
            guardar.set_sensitive(bool(host.get_text().strip()))
        host.connect("changed", validar)
        validar()

        caja.show_all()
        respuesta = dialogo.run()
        if respuesta == Gtk.ResponseType.OK:
            try:
                dato = normalizar_maquina({
                    "nombre": nombre.get_text(), "host": host.get_text(),
                    "usuario": usuario.get_text(), "puerto": puerto.get_text(),
                    "clave": clave.get_text()}, base)
            except ValueError as error:
                self.avisar(str(error), malo=True)
            else:
                equipos = leer_maquinas()
                if maquina:
                    for indice, existente in enumerate(equipos):
                        if existente.get("id") == maquina.get("id"):
                            equipos[indice] = dato
                            break
                    else:
                        equipos.append(dato)
                else:
                    equipos.append(dato)
                guardar_maquinas(equipos)
                self.recargar_equipos()
                self.avisar("Equipo guardado.")
        dialogo.destroy()

    def _pintar_rail_equipos(self):
        if not hasattr(self, "rail_equipos_lista"):
            return
        for hijo in self.rail_equipos_lista.get_children():
            hijo.destroy()
        if not self.maquinas:
            self.rail_equipos.hide()
            return
        self.rail_equipos_titulo.set_label(f"EQUIPOS · {len(self.maquinas)}")
        for maquina in self.maquinas[:4]:
            fila = Gtk.Button()
            fila.set_relief(Gtk.ReliefStyle.NONE)
            con_estilo(fila, "rail-tarea")
            linea = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            punto = Gtk.Label()
            punto.set_markup("<span foreground='#9dc08b' size='small'>●</span>")
            linea.pack_start(punto, False, False, 0)
            texto = Gtk.Label(label=maquina.get("nombre", ""))
            texto.set_xalign(0)
            texto.set_ellipsize(Pango.EllipsizeMode.END)
            texto.set_max_width_chars(14)
            linea.pack_start(texto, True, True, 0)
            fila.add(linea)
            fila.set_tooltip_text(f"{self._destino_equipo(maquina)}\nClic para abrir un terminal SSH")
            fila.connect("clicked", lambda _b, m=maquina: self._abrir_ssh(m))
            self.rail_equipos_lista.pack_start(fila, False, False, 0)
        self.rail_equipos.show()
        for hijo in self.rail_equipos.get_children():
            hijo.show_all()

    # ── estado y avisos ─────────────────────────────────────
    def abrir_personalizar(self):
        if self._dialogo_personalizar is not None:
            self._dialogo_personalizar.present()
            return
        dialogo = Gtk.Dialog(title="Personalizar Timón", transient_for=self, modal=False)
        dialogo.set_default_size(620, 640)
        dialogo.add_button("Restablecer", Gtk.ResponseType.CANCEL)
        dialogo.add_button("Cerrar", Gtk.ResponseType.CLOSE)
        self._dialogo_personalizar = dialogo
        content = dialogo.get_content_area()
        content.set_spacing(10)
        content.set_margin_start(16)
        content.set_margin_end(16)
        content.set_margin_top(10)
        content.set_margin_bottom(8)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        scroll.add(caja)
        content.pack_start(scroll, True, True, 0)

        def seccion(texto):
            lbl = etiqueta(texto.upper(), "rotulo")
            caja.pack_start(lbl, False, False, 2)
            return lbl

        # Temas
        seccion("Temas de un clic")
        temas = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for clave, nombre in (("timon", "Timón"), ("noche", "Noche"),
                              ("papel", "Papel"), ("contraste", "Contraste")):
            datos = PRESETS[clave]
            fila = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            for color in (datos.get("fondo", self.cfg["fondo"]),
                          datos.get("acento", self.cfg["acento"]),
                          datos.get("vino", self.cfg["vino"])):
                punto = Gtk.Label()
                punto.set_markup(f"<span foreground='{color}'>■</span>")
                fila.pack_start(punto, False, False, 0)
            fila.pack_start(Gtk.Label(label=nombre), False, False, 0)
            boton = Gtk.Button()
            boton.add(fila)
            boton.connect("clicked", lambda _b, c=clave: self._aplicar_preset(c))
            temas.pack_start(boton, True, True, 0)
        caja.pack_start(temas, False, False, 0)

        # Vista previa
        seccion("Vista previa")
        self.preview_caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.preview_caja.set_size_request(-1, 150)
        marco = Gtk.Frame()
        marco.add(self.preview_caja)
        caja.pack_start(marco, False, False, 0)
        self._construir_preview()

        # Colores
        seccion("Colores")
        grid = Gtk.Grid(column_spacing=10, row_spacing=5)
        fila = 0

        def color(clave, nombre):
            nonlocal fila
            lbl = Gtk.Label(label=nombre)
            lbl.set_xalign(0)
            boton = Gtk.ColorButton()
            boton.set_use_alpha(False)
            rgba = Gdk.RGBA()
            rgba.parse(self.cfg[clave])
            boton.set_rgba(rgba)
            boton.connect("color-set", lambda b, k=clave: self._cambiar_color(k, b.get_rgba()))
            grid.attach(lbl, 0, fila, 1, 1)
            grid.attach(boton, 1, fila, 1, 1)
            fila += 1

        color("fondo", "Fondo")
        color("superficie", "Tarjetas y paneles")
        color("texto", "Texto")
        color("tenue", "Texto secundario")
        color("acento", "Acento (latón)")
        color("vino", "Vino (marca)")
        color("boton", "Botones")
        color("terminal_fondo", "Fondo de la terminal")
        color("terminal_texto", "Texto de la terminal")
        caja.pack_start(grid, False, False, 0)

        # Tipografía
        seccion("Letras y tamaños")
        fuentes = Gtk.Grid(column_spacing=10, row_spacing=5)
        lbl_ui = Gtk.Label(label="Interfaz")
        lbl_ui.set_xalign(0)
        fuente_ui = Gtk.FontButton()
        fuente_ui.set_font_name(f"{self.cfg['fuente_ui']} {int(self.cfg['tam_ui'])}")
        fuente_ui.connect("font-set", lambda b: self._cambiar_fuente("ui", b.get_font_name()))
        fuentes.attach(lbl_ui, 0, 0, 1, 1)
        fuentes.attach(fuente_ui, 1, 0, 1, 1)
        lbl_term = Gtk.Label(label="Terminal")
        lbl_term.set_xalign(0)
        fuente_term = Gtk.FontButton()
        fuente_term.set_font_name(f"{self.cfg['fuente_term']} {int(self.cfg['tam_term'])}")
        fuente_term.connect("font-set", lambda b: self._cambiar_fuente("terminal", b.get_font_name()))
        fuentes.attach(lbl_term, 0, 1, 1, 1)
        fuentes.attach(fuente_term, 1, 1, 1, 1)
        caja.pack_start(fuentes, False, False, 0)

        # Distribución
        seccion("Distribución")
        dist = Gtk.Grid(column_spacing=10, row_spacing=6)
        lbl_dens = Gtk.Label(label="Densidad")
        lbl_dens.set_xalign(0)
        dens = Gtk.ComboBoxText()
        for clave, nombre in (("compacta", "Compacta"), ("normal", "Normal"), ("amplia", "Amplia")):
            dens.append(clave, nombre)
        dens.set_active_id(self.cfg.get("densidad", "normal"))
        dens.connect("changed", lambda c: self._cambiar_densidad(c.get_active_id()))
        dist.attach(lbl_dens, 0, 0, 1, 1)
        dist.attach(dens, 1, 0, 1, 1)

        lbl_layout = Gtk.Label(label="Terminales")
        lbl_layout.set_xalign(0)
        layout = Gtk.ComboBoxText()
        layout.append("pestanas", "Pestañas (una cada vez)")
        layout.append("horizontal", "Dos juntas · lado a lado")
        layout.append("vertical", "Dos juntas · arriba y abajo")
        if self.cfg.get("dividida"):
            layout.set_active_id("vertical" if self.cfg.get("dividida_vertical") else "horizontal")
        else:
            layout.set_active_id("pestanas")
        layout.connect("changed", lambda c: self._cambiar_layout(c.get_active_id()))
        dist.attach(lbl_layout, 0, 1, 1, 1)
        dist.attach(layout, 1, 1, 1, 1)

        lbl_barra = Gtk.Label(label="Barra lateral")
        lbl_barra.set_xalign(0)
        switch = Gtk.Switch()
        switch.set_active(bool(self.cfg.get("sidebar_visible", True)))
        switch.connect("notify::active", lambda s, _p: self._cambiar_barra_visible(s.get_active()))
        dist.attach(lbl_barra, 0, 2, 1, 1)
        dist.attach(switch, 1, 2, 1, 1)

        lbl_paleta = Gtk.Label(label="Colores del terminal")
        lbl_paleta.set_xalign(0)
        paleta = Gtk.ComboBoxText()
        for clave, nombre in (("timon", "Timón"), ("gruvbox", "Gruvbox"),
                              ("solar", "Solarized"), ("claro", "Claro")):
            paleta.append(clave, nombre)
        paleta.set_active_id(self.cfg.get("paleta", "timon"))
        paleta.connect("changed", lambda c: self._cambiar_paleta(c.get_active_id()))
        dist.attach(lbl_paleta, 0, 4, 1, 1)
        dist.attach(paleta, 1, 4, 1, 1)

        lbl_lado = Gtk.Label(label="Lado de la barra")
        lbl_lado.set_xalign(0)
        lado = Gtk.ComboBoxText()
        lado.append("izquierda", "Izquierda")
        lado.append("derecha", "Derecha")
        lado.set_active_id(self.cfg.get("sidebar_lado", "izquierda"))
        lado.connect("changed", lambda c: self._cambiar_lado(c.get_active_id()))
        dist.attach(lbl_lado, 0, 5, 1, 1)
        dist.attach(lado, 1, 5, 1, 1)

        lbl_ancho = Gtk.Label(label="Ancho de la barra")
        lbl_ancho.set_xalign(0)
        ancho = Gtk.SpinButton.new_with_range(170, 340, 2)
        ancho.set_value(float(self.cfg.get("sidebar", 214)))
        ancho.connect("value-changed", lambda s: self._cambiar_ancho(s.get_value()))
        dist.attach(lbl_ancho, 0, 3, 1, 1)
        dist.attach(ancho, 1, 3, 1, 1)
        caja.pack_start(dist, False, False, 0)

        # Imagen de la barra
        seccion("Imagen de la barra lateral")
        imagen_caja = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        selector = Gtk.FileChooserButton(title="Elegir imagen", action=Gtk.FileChooserAction.OPEN)
        filtro = Gtk.FileFilter()
        filtro.set_name("Imágenes")
        filtro.add_mime_type("image/*")
        selector.add_filter(filtro)
        if self.cfg.get("imagen_rail") and os.path.isfile(self.cfg["imagen_rail"]):
            try:
                selector.set_filename(self.cfg["imagen_rail"])
            except Exception:
                pass
        selector.connect("file-set", lambda s: self._cambiar_imagen(s.get_filename()))
        quitar = Gtk.Button(label="Quitar")
        quitar.connect("clicked", lambda *_: self._cambiar_imagen(""))
        imagen_caja.pack_start(selector, True, True, 0)
        imagen_caja.pack_start(quitar, False, False, 0)
        caja.pack_start(imagen_caja, False, False, 0)

        nota = etiqueta("Los cambios se aplican al momento y se guardan solos. "
                        "Restablecer vuelve al tema original.", "nota")
        nota.set_line_wrap(True)
        caja.pack_start(nota, False, False, 0)

        dialogo.connect("response", self._respuesta_personalizar)
        dialogo.connect("destroy", lambda *_: setattr(self, "_dialogo_personalizar", None))
        dialogo.show_all()
        self._actualizar_preview()

    def _aplicar_preset(self, clave: str):
        self.cfg.update(PRESETS.get(clave, {}))
        guardar_config(self.cfg)
        self.aplicar_config()
        self._actualizar_preview()
        self.avisar(f"Tema «{clave}» aplicado.")
        if self._dialogo_personalizar is not None:
            dialogo = self._dialogo_personalizar
            dialogo.destroy()
            GLib.idle_add(self.abrir_personalizar)

    def _cambiar_color(self, clave: str, rgba: Gdk.RGBA):
        self.cfg[clave] = rgba.to_string()
        guardar_config(self.cfg)
        self.aplicar_config()
        self._actualizar_preview()

    def _cambiar_fuente(self, cual: str, nombre: str):
        desc = Pango.FontDescription(nombre)
        familia = desc.get_family() or self.cfg["fuente_ui"]
        tamano = max(7, round(desc.get_size() / Pango.SCALE)) if desc.get_size() > 0 else 12
        if cual == "ui":
            self.cfg["fuente_ui"] = familia
            self.cfg["tam_ui"] = tamano
        else:
            self.cfg["fuente_term"] = familia
            self.cfg["tam_term"] = tamano
        guardar_config(self.cfg)
        self.aplicar_config()
        self._actualizar_preview()

    def _cambiar_paleta(self, valor):
        if valor:
            self.cfg["paleta"] = valor
            guardar_config(self.cfg)
            self.aplicar_config()
            self._actualizar_preview()

    def _cambiar_densidad(self, valor):
        if valor:
            self.cfg["densidad"] = valor
            guardar_config(self.cfg)
            self.aplicar_config()
            self._actualizar_preview()

    def _cambiar_layout(self, valor):
        if not valor:
            return
        self.cfg["dividida"] = valor in {"horizontal", "vertical"}
        self.cfg["dividida_vertical"] = valor == "vertical"
        guardar_config(self.cfg)
        if self.paned is not None:
            self.paned.set_orientation(
                Gtk.Orientation.VERTICAL if self.cfg["dividida_vertical"]
                else Gtk.Orientation.HORIZONTAL)
        self.alternar_dividida(self.cfg["dividida"])
        self._actualizar_preview()

    def _cambiar_barra_visible(self, visible: bool):
        self.cfg["sidebar_visible"] = bool(visible)
        guardar_config(self.cfg)
        self.rail.set_visible(bool(visible) and not self.completo)
        self._actualizar_preview()

    def _cambiar_lado(self, valor):
        if valor in {"izquierda", "derecha"}:
            self.cfg["sidebar_lado"] = valor
            guardar_config(self.cfg)
            self.aplicar_config()
            self._actualizar_preview()

    def _cambiar_ancho(self, valor):
        self.cfg["sidebar"] = int(valor)
        guardar_config(self.cfg)
        self.rail.set_size_request(int(valor), -1)
        self._actualizar_preview()

    def _cambiar_imagen(self, ruta: str):
        self.cfg["imagen_rail"] = ruta or ""
        guardar_config(self.cfg)
        self.aplicar_config()
        self._actualizar_preview()

    def _respuesta_personalizar(self, dialogo, respuesta):
        if respuesta == Gtk.ResponseType.CANCEL:
            self.cfg = dict(CFG_DEFECTO)
            guardar_config(self.cfg)
            if self.paned is not None:
                self.alternar_dividida(False)
            self.aplicar_config()
            dialogo.destroy()
            self.avisar("Tema original restablecido.")
            GLib.idle_add(self.abrir_personalizar)
        else:
            dialogo.destroy()

    def _actualizar_preview(self):
        self._construir_preview()

    def _construir_preview(self):
        if not hasattr(self, "preview_caja"):
            return
        for hijo in self.preview_caja.get_children():
            hijo.destroy()

        def color(clave):
            rgba = Gdk.RGBA()
            try:
                rgba.parse(self.cfg[clave])
            except Exception:
                rgba.parse("#000000")
            return rgba

        def caja(color_clave=None, clase=None, ancho=-1, alto=-1):
            evento = Gtk.EventBox()
            evento.set_visible_window(True)
            if color_clave:
                evento.override_background_color(Gtk.StateFlags.NORMAL, color(color_clave))
            if clase:
                con_estilo(evento, clase)
            evento.set_size_request(ancho, alto)
            return evento

        rail = caja("vino", "preview-rail", 68, -1)
        contenido = caja("fondo")
        caja_contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cabecera = caja("superficie", None, -1, 16)
        caja_contenido.pack_start(cabecera, False, False, 0)

        tarjeta = caja("superficie", "preview-tarjeta", -1, 34)
        tarjeta.set_margin_start(10)
        tarjeta.set_margin_end(10)
        caja_contenido.pack_start(tarjeta, False, False, 0)

        area = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if not self.cfg.get("dividida_vertical")
                       else Gtk.Orientation.VERTICAL, spacing=4)
        area.set_margin_start(10)
        area.set_margin_end(10)
        area.set_margin_bottom(10)
        paneles = 2 if self.cfg.get("dividida") else 1
        for _ in range(paneles):
            panel = caja("terminal_fondo", None, -1, -1)
            panel.set_hexpand(True)
            panel.set_vexpand(True)
            interior = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            linea = caja("acento", None, 28, 2)
            linea.set_margin_start(6)
            linea.set_margin_top(6)
            interior.pack_start(linea, False, False, 0)
            panel.add(interior)
            area.pack_start(panel, True, True, 0)
        caja_contenido.pack_start(area, True, True, 0)
        contenido.add(caja_contenido)
        if self.cfg.get("sidebar_lado") == "derecha":
            self.preview_caja.pack_start(contenido, True, True, 0)
            self.preview_caja.pack_end(rail, False, False, 0)
        else:
            self.preview_caja.pack_start(rail, False, False, 0)
            self.preview_caja.pack_start(contenido, True, True, 0)
        self.preview_caja.show_all()

    def _actualizar_estado(self):
        try:
            disco = leer_tareas()
        except Exception:
            disco = None
        if disco is not None and disco != self.tareas:
            self.tareas = disco
            if getattr(self, "vista", "") == "tareas":
                self.recargar_tareas()
            else:
                self._pintar_rail_tareas()

        def trabajo():
            ollama = ollama_vivo()
            ok, _, _ = sesiones_opencode()
            GLib.idle_add(self._pintar_estado, ollama, ok)
        threading.Thread(target=trabajo, daemon=True).start()
        return True

    def _pintar_estado(self, ollama: bool, opencode: bool):
        self.punto_ollama.set_markup(
            f"<span foreground='{'#9dc08b' if ollama else '#d98b72'}'>●</span>  Ollama"
            f"   <span foreground='#a08a73'>{'listo' if ollama else 'parado'}</span>")
        self.punto_opencode.set_markup(
            f"<span foreground='{'#9dc08b' if opencode else '#d98b72'}'>●</span>  OpenCode"
            f"   <span foreground='#a08a73'>{'listo' if opencode else 'sin respuesta'}</span>")
        if hasattr(self, "ia_estado") and ollama:
            self.ia_estado.set_text("Ollama · 127.0.0.1")
        return False

    def avisar(self, texto: str, malo: bool = False):
        self._aviso_id += 1
        ident = self._aviso_id
        self.aviso.set_text(texto)
        contexto = self.aviso.get_style_context()
        if malo:
            contexto.add_class("malo")
        else:
            contexto.remove_class("malo")
        self.aviso_reveal.set_reveal_child(True)

        def cerrar():
            if ident == self._aviso_id:
                self.aviso_reveal.set_reveal_child(False)
            return False
        GLib.timeout_add(4200, cerrar)

    # ── dictado local ───────────────────────────────────────
    def _recordar_editable(self, widget, _evento=None):
        self.ultimo_editable = widget
        return False

    def alternar_dictado(self, objetivo=None):
        if objetivo is not None:
            self.ultimo_editable = objetivo
        if self.grabando:
            self._detener_grabacion()
            return
        if not WHISPER.exists():
            self.avisar("Falta whisper-ctranslate2 en ~/.local/bin.", malo=True)
            return
        if shutil.which("pw-record"):
            orden = ["pw-record", "--rate=16000", "--channels=1", "--format=s16"]
        elif shutil.which("arecord"):
            orden = ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav"]
        else:
            self.avisar("No hay grabador de audio (pw-record o arecord).", malo=True)
            return
        DATOS.mkdir(parents=True, exist_ok=True)
        fd, ruta = tempfile.mkstemp(prefix="voz-", suffix=".wav", dir=DATOS)
        os.close(fd)
        self.ruta_grabacion = ruta
        orden.append(ruta)
        try:
            self.proceso_grabacion = subprocess.Popen(
                orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as error:
            self.avisar(f"No pude abrir el micrófono: {error}", malo=True)
            return
        self.grabando = True
        self.mic.get_style_context().add_class("grabando")
        self.mic.set_image(Gtk.Image.new_from_icon_name("media-playback-stop-symbolic",
                                                        Gtk.IconSize.BUTTON))
        self.avisar("Grabando… pulsa el micrófono otra vez para transcribir.")
        GLib.timeout_add(600, self._comprobar_grabacion)

    def _comprobar_grabacion(self):
        if self.grabando and self.proceso_grabacion and self.proceso_grabacion.poll() is not None:
            self.avisar("La grabación se detuvo sola. Revisa el micrófono.", malo=True)
            self._detener_grabacion(transcribir=False)
            return False
        return False

    def _detener_grabacion(self, transcribir: bool = True):
        proc = self.proceso_grabacion
        if proc and proc.poll() is None:
            try:
                proc.send_signal(signal.SIGINT)
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass
        self.proceso_grabacion = None
        self.grabando = False
        self.mic.get_style_context().remove_class("grabando")
        self.mic.set_image(Gtk.Image.new_from_icon_name("audio-input-microphone-symbolic",
                                                        Gtk.IconSize.BUTTON))
        if transcribir and self.ruta_grabacion and os.path.getsize(self.ruta_grabacion) > 800:
            self.avisar("Transcribiendo…")
            threading.Thread(target=self._transcribir,
                             args=(self.ruta_grabacion,), daemon=True).start()
        elif transcribir:
            self.avisar("No se grabó audio.", malo=True)
        self.ruta_grabacion = ""

    def _parar_grabacion(self, silencioso=False):
        if self.grabando:
            self._detener_grabacion(transcribir=False)

    def _transcribir(self, ruta: str):
        carpeta = Path(ruta).parent
        orden = [str(WHISPER), ruta, "--model", WHISPER_MODELO, "--language", "es",
                 "--task", "transcribe", "--output_format", "txt",
                 "--output_dir", str(carpeta), "--vad_filter", "True",
                 "--compute_type", "int8",
                 "--threads", str(max(2, min(8, os.cpu_count() or 4))),
                 "--initial_prompt", "Kathenix, OpenCode, Timón, Laravel, WhatsApp, Venezuela."]
        texto = ""
        try:
            subprocess.run(orden, capture_output=True, text=True, timeout=240)
            salida = Path(ruta).with_suffix(".txt")
            if salida.exists():
                texto = salida.read_text("utf-8", errors="replace").strip()
        except Exception as error:
            GLib.idle_add(self.avisar, f"No pude transcribir: {error}", True)
            return
        finally:
            for ruta_borrar in (ruta, str(Path(ruta).with_suffix(".txt"))):
                try:
                    os.unlink(ruta_borrar)
                except OSError:
                    pass
        GLib.idle_add(self._insertar_dictado, texto)

    def _insertar_dictado(self, texto: str):
        objetivo = self.ultimo_editable
        if objetivo is not None and objetivo is getattr(self, "term_entrada", None):
            texto = corregir_dictado_terminal(texto)
        else:
            texto = corregir_dictado(texto)
        if not texto:
            self.avisar("No se entendió nada en la grabación.", malo=True)
            return False
        if isinstance(objetivo, Gtk.Entry):
            posicion = objetivo.get_position()
            objetivo.insert_text(texto, posicion)
            objetivo.set_position(posicion + len(texto))
            objetivo.grab_focus()
            self.avisar("Insertado.")
        elif isinstance(objetivo, Gtk.TextView):
            objetivo.get_buffer().insert_at_cursor(texto)
            objetivo.grab_focus()
            self.avisar("Insertado.")
        else:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(texto, -1)
            self.avisar("Copiado al portapapeles.")
        return False


class Aplicacion(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=os.environ.get("TIMON_APP_ID", "com.kathenix.timon"),
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

    def do_activate(self):
        ventana = self.props.active_window
        if not ventana:
            ventana = Ventana(self)
        ventana.present()

    def do_command_line(self, linea):
        argumentos = linea.get_arguments()[1:]
        vista = None
        if "--vista" in argumentos:
            try:
                vista = argumentos[argumentos.index("--vista") + 1]
            except IndexError:
                vista = None
        enfoque = "--enfoque" in argumentos or "--terminal" in argumentos
        normal = "--normal" in argumentos
        self.activate()
        ventana = self.props.active_window
        if ventana:
            if vista in {"terminal", "tareas", "ia", "opencode", "equipos"}:
                ventana.ir(vista)
            if enfoque:
                ventana.alternar_completo(True)
            elif normal:
                ventana.alternar_completo(False)
            if "--personalizar" in argumentos:
                ventana.abrir_personalizar()
        return 0


def cargar_tema():
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
    proveedor = Gtk.CssProvider()
    css = RAIZ / "timon-gtk.css"
    if css.exists():
        proveedor.load_from_path(str(css))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), proveedor,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def main():
    cargar_tema()
    app = Aplicacion()
    app.run([sys.argv[0]] + sys.argv[1:])


if __name__ == "__main__":
    main()
