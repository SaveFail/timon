#!/usr/bin/env python3
"""Timón — cabina de trabajo local: tareas, terminales y modelos de IA.

Solo biblioteca estándar. Sin dependencias, sin servicios externos.
  - Terminales reales por PTY (varias a la vez, compartibles por SSE).
  - Tareas con pasos y progreso, guardadas en data/tareas.json.
  - Puente con Ollama (modelos locales) y con OpenCode (sesiones).
  - Dictado local con whisper-ctranslate2 (el dictado del navegador va aparte).

Arranque:  ./run.sh          (o  python3 servidor.py --puerto 8096)
"""

from __future__ import annotations

import codecs
import fcntl
import hmac
import json
import os
import pty
import queue
import re
import secrets
import select
import shutil
import socket
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit

from maquinas import (analizar_tmux, argv_ssh, guardar_maquinas, hosts_ssh_config,
                      leer_maquinas, mensaje_ssh_error, nombre_tmux,
                      normalizar_maquina)

RAIZ = Path(__file__).resolve().parent
PUBLICO = RAIZ / "public"
DATOS = Path(os.environ.get("TIMON_DATOS", RAIZ / "data"))
ARCHIVO_TAREAS = DATOS / "tareas.json"
PUERTO = int(os.environ.get("TIMON_PUERTO", "8096"))
HOST = os.environ.get("TIMON_HOST", "127.0.0.1")
CLAVE_WEB = os.environ.get("TIMON_WEB_CLAVE", "").strip()
ARCHIVO_CLAVE = DATOS / "web.json"
RUTAS_PUBLICAS = {
    "/manifest.webmanifest", "/favicon.svg",
    "/icono-180.png", "/icono-192.png", "/icono-512.png",
    "/conectar.html", "/conectar.js", "/vendor/qrcode.min.js",
}

OLLAMA = os.environ.get("TIMON_OLLAMA", "http://127.0.0.1:11434").rstrip("/")
OPENCODE = os.environ.get("TIMON_OPENCODE", "http://127.0.0.1:49374").rstrip("/")
WHISPER = Path(os.environ.get(
    "TIMON_WHISPER", str(Path.home() / ".local/bin/whisper-ctranslate2")))
WHISPER_MODELO = os.environ.get("TIMON_WHISPER_MODELO", "small")
OPENCODE_CONFIG = Path.home() / ".config/opencode/service.json"
OPENCODE_BIN = Path.home() / ".opencode/bin/opencode"

MAX_HISTORIAL = 160_000  # caracteres de scrollback por terminal
MAX_TERMINALES = 24

DATOS.mkdir(parents=True, exist_ok=True)

TIPOS = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".txt": "text/plain; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
}

# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------


def ahora() -> float:
    return time.time()


def log(*partes: object) -> None:
    print(time.strftime("%H:%M:%S"), *partes, flush=True)


def clave_persistente() -> str:
    """Lee o crea la clave de acceso web para usarla desde el iPhone."""
    try:
        datos = json.loads(ARCHIVO_CLAVE.read_text("utf-8"))
        clave = str(datos.get("clave", "") or "").strip()
        if clave:
            return clave
    except Exception:
        pass
    clave = secrets.token_urlsafe(18)
    guardar_clave_web(clave)
    return clave


def guardar_clave_web(clave: str) -> None:
    try:
        DATOS.mkdir(parents=True, exist_ok=True)
        temporal = ARCHIVO_CLAVE.with_suffix(".tmp")
        temporal.write_text(json.dumps({"clave": clave}, indent=1), "utf-8")
        os.replace(temporal, ARCHIVO_CLAVE)
    except OSError:
        pass


def ip_local() -> str:
    """IP de la red local (la que usaría para salir), sin enviar tráfico."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 80))
            return s.getsockname()[0]
    except OSError:
        return ""


def json_seguro(valor) -> bytes:
    return json.dumps(valor, ensure_ascii=False).encode("utf-8")


def leer_json_cuerpo(handler: BaseHTTPRequestHandler, limite: int = 4 * 1024 * 1024) -> dict:
    try:
        largo = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        largo = 0
    if largo <= 0:
        return {}
    if largo > limite:
        raise ValueError("cuerpo demasiado grande")
    crudo = handler.rfile.read(largo)
    if not crudo:
        return {}
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("El cuerpo no es JSON válido.") from error
    if not isinstance(datos, dict):
        raise ValueError("El cuerpo debe ser un objeto JSON.")
    return datos


# --------------------------------------------------------------------------
# tareas
# --------------------------------------------------------------------------

_candado_tareas = threading.RLock()
_tareas: list[dict] = []

SEMILLA = [
    {
        "titulo": "Estrenar Timón",
        "proyecto": "Timón",
        "nota": "La cabina ya está montada. Marca lo que vayas probando.",
        "estado": "pendiente",
        "pasos": [
            {"texto": "Abrir una terminal con el botón +", "hecho": False},
            {"texto": "Probar el dictado con el micrófono", "hecho": False},
            {"texto": "Preguntar algo a la IA local", "hecho": False},
        ],
    },
]


def _normalizar_tarea(datos: dict, base: dict | None = None) -> dict:
    tarea = dict(base or {})
    if "titulo" in datos:
        limpio = str(datos["titulo"]).strip()[:200]
        if not limpio:
            raise ValueError("La tarea necesita un título.")
        tarea["titulo"] = limpio
    tarea.setdefault("titulo", "Sin título")
    if "proyecto" in datos:
        tarea["proyecto"] = str(datos["proyecto"] or "").strip()[:60]
    tarea.setdefault("proyecto", "")
    if "nota" in datos:
        tarea["nota"] = str(datos["nota"] or "").strip()[:2000]
    tarea.setdefault("nota", "")
    if "estado" in datos and datos["estado"] in {"pendiente", "curso", "hecha"}:
        if datos["estado"] == "hecha" and tarea.get("estado") != "hecha":
            tarea["hecha_en"] = ahora()
        if datos["estado"] != "hecha":
            tarea["hecha_en"] = None
        tarea["estado"] = datos["estado"]
    tarea.setdefault("estado", "pendiente")
    if "pasos" in datos:
        pasos = []
        for paso in datos.get("pasos") or []:
            if isinstance(paso, str):
                pasos.append({"texto": paso.strip()[:300], "hecho": False})
            elif isinstance(paso, dict):
                texto = str(paso.get("texto", "")).strip()[:300]
                if texto:
                    pasos.append({"texto": texto, "hecho": bool(paso.get("hecho"))})
        tarea["pasos"] = pasos[:60]
    tarea.setdefault("pasos", [])
    tarea.setdefault("creada", ahora())
    tarea["actualizada"] = ahora()
    return tarea


def _leer_tareas() -> None:
    global _tareas
    with _candado_tareas:
        if ARCHIVO_TAREAS.exists():
            try:
                datos = json.loads(ARCHIVO_TAREAS.read_text("utf-8"))
                _tareas = [t for t in datos.get("tareas", []) if isinstance(t, dict)]
            except Exception as error:  # archivo corrupto: copia y empezar limpio
                ARCHIVO_TAREAS.replace(ARCHIVO_TAREAS.with_suffix(".roto.json"))
                log("tareas ilegibles:", error)
                _tareas = []
        if not _tareas:
            _tareas = [_normalizar_tarea(t) | {"id": "ta" + uuid.uuid4().hex[:6]} for t in SEMILLA]
            _guardar_tareas()


def _guardar_tareas() -> None:
    with _candado_tareas:
        temporal = ARCHIVO_TAREAS.with_suffix(".tmp")
        temporal.write_text(
            json.dumps({"tareas": _tareas}, ensure_ascii=False, indent=1), "utf-8")
        os.replace(temporal, ARCHIVO_TAREAS)


def tareas_lista() -> list[dict]:
    with _candado_tareas:
        return sorted(_tareas, key=lambda t: (t.get("estado") == "hecha",
                                             -(t.get("actualizada") or 0)))


# --------------------------------------------------------------------------
# terminales por PTY
# --------------------------------------------------------------------------


class Terminal:
    def __init__(self, titulo: str, cwd: str, argv: list[str], origen: str = "shell"):
        self.id = "t" + uuid.uuid4().hex[:8]
        self.titulo = titulo or "Terminal"
        self.cwd = cwd
        self.origen = origen
        self.creada = ahora()
        self.viva = True
        self.terminada = False
        self.codigo = None
        self.cols, self.rows = 120, 32
        self.historial: list[str] = []
        self.historial_largo = 0
        self.seq = 0
        self.suscriptores: list[queue.Queue] = []
        self.candado = threading.Lock()
        self.decodificador = codecs.getincrementaldecoder("utf-8")("replace")

        argv = [shutil.which(argv[0]) or argv[0]] + argv[1:]
        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        env["TIMON"] = "1"
        ruta_extra = str(Path.home() / ".opencode/bin")
        if ruta_extra not in env.get("PATH", ""):
            env["PATH"] = ruta_extra + ":" + env.get("PATH", "")

        pid, fd = pty.fork()
        if pid == 0:  # hijo
            try:
                os.chdir(cwd)
                os.execvpe(argv[0], argv, env)
            except Exception:
                pass
            os._exit(127)
        self.pid, self.fd = pid, fd
        self.redimensionar(self.cols, self.rows)
        threading.Thread(target=self._leer, daemon=True).start()
        log(f"terminal {self.id} ({origen}) en {cwd}: {' '.join(argv)}")

    # -- E/S -------------------------------------------------------------
    def _avisar(self, evento: dict) -> None:
        evento = dict(evento)
        evento.setdefault("id", self.id)
        with self.candado:
            destinos = list(self.suscriptores)
        with _candado_globales:
            destinos += list(_globales)
        for cola in destinos:
            try:
                cola.put_nowait(evento)
            except queue.Full:
                pass

    def _leer(self) -> None:
        while True:
            try:
                listo, _, _ = select.select([self.fd], [], [], 0.5)
            except (OSError, ValueError):
                break
            if not listo:
                if not self.viva:
                    break
                continue
            try:
                crudo = os.read(self.fd, 65536)
            except OSError:
                break
            if not crudo:
                break
            texto = self.decodificador.decode(crudo)
            if not texto:
                continue
            with self.candado:
                self.seq += 1
                self.historial.append(texto)
                self.historial_largo += len(texto)
                while self.historial_largo > MAX_HISTORIAL and self.historial:
                    sobra = self.historial_largo - MAX_HISTORIAL
                    primero = self.historial[0]
                    if len(primero) <= sobra:
                        self.historial.pop(0)
                        self.historial_largo -= len(primero)
                    else:
                        self.historial[0] = primero[sobra:]
                        self.historial_largo -= sobra
                        break
            self._avisar({"tipo": "salida", "d": texto, "n": self.seq})
        self._terminar()

    def _terminar(self) -> None:
        if self.terminada:
            return
        self.terminada = True
        self.viva = False
        codigo = None
        try:
            pid, estado = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                codigo = os.waitstatus_to_exitcode(estado)
        except (ChildProcessError, OSError):
            pass
        self.codigo = codigo
        try:
            os.close(self.fd)
        except OSError:
            pass
        self._avisar({"tipo": "fin", "codigo": codigo})
        log(f"terminal {self.id} terminada ({codigo})")

    def escribir(self, datos: str) -> None:
        if not self.viva:
            raise OSError("terminal cerrada")
        pendiente = datos.encode("utf-8")
        while pendiente:
            escrito = os.write(self.fd, pendiente)
            if escrito <= 0:
                raise OSError("no se pudo escribir en la terminal")
            pendiente = pendiente[escrito:]

    def redimensionar(self, cols: int, filas: int) -> None:
        self.cols = max(20, min(500, int(cols)))
        self.rows = max(5, min(200, int(filas)))
        try:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ,
                        struct.pack("HHHH", self.rows, self.cols, 0, 0))
        except OSError:
            pass

    def matar(self) -> None:
        if not self.viva:
            return
        try:
            os.killpg(os.getpgid(self.pid), signal.SIGHUP)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                os.kill(self.pid, signal.SIGHUP)
            except OSError:
                pass
        self.viva = False
        try:
            self._avisar({"tipo": "fin", "codigo": None})
        except Exception:
            pass

    def suscribir(self) -> queue.Queue:
        cola: queue.Queue = queue.Queue(maxsize=4000)
        with self.candado:
            self.suscriptores.append(cola)
        return cola

    def desuscribir(self, cola: queue.Queue) -> None:
        with self.candado:
            if cola in self.suscriptores:
                self.suscriptores.remove(cola)

    def instantanea(self) -> tuple[str, int]:
        with self.candado:
            return "".join(self.historial), self.seq

    def ficha(self) -> dict:
        return {
            "id": self.id,
            "titulo": self.titulo,
            "cwd": self.cwd,
            "origen": self.origen,
            "viva": self.viva,
            "codigo": self.codigo,
            "creada": self.creada,
            "cols": self.cols,
            "rows": self.rows,
        }


_terminiales: dict[str, Terminal] = {}
_candado_terminiales = threading.Lock()
_globales: list[queue.Queue] = []
_candado_globales = threading.Lock()


def terminales_lista() -> list[dict]:
    with _candado_terminiales:
        return [t.ficha() for t in _terminiales.values()]


def terminales_limpiar() -> None:
    with _candado_terminiales:
        ahora_ = ahora()
        for tid, term in list(_terminiales.items()):
            if not term.viva and ahora_ - term.creada > 600:
                _terminiales.pop(tid, None)


def terminal_crear(titulo: str, cwd: str, argv: list[str] | None, origen: str) -> Terminal:
    terminales_limpiar()
    with _candado_terminiales:
        vivas = sum(1 for t in _terminiales.values() if t.viva)
        if vivas >= MAX_TERMINALES:
            raise ValueError("demasiadas terminales abiertas")
        if len(_terminiales) > MAX_TERMINALES * 2:
            for tid, t in list(_terminiales.items()):
                if not t.viva:
                    _terminiales.pop(tid, None)
    cwd = os.path.expanduser(cwd or str(Path.home()))
    if not os.path.isdir(cwd):
        cwd = str(Path.home())
    if not argv:
        shell = os.environ.get("SHELL") or "/bin/bash"
        argv = [shell]
    term = Terminal(titulo or "Terminal", cwd, argv, origen)
    with _candado_terminiales:
        _terminiales[term.id] = term
    return term


# --------------------------------------------------------------------------
# equipos SSH
# --------------------------------------------------------------------------

_CANDADO_EQUIPOS = threading.Lock()


def equipo_guardar(datos: dict) -> dict:
    with _CANDADO_EQUIPOS:
        equipos = leer_maquinas()
        ident = str(datos.get("id", "") or "")
        base = next((m for m in equipos if m.get("id") == ident), None)
        equipo = normalizar_maquina(datos, base)
        if base is None:
            equipos.append(equipo)
        else:
            equipos = [equipo if m.get("id") == ident else m for m in equipos]
        guardar_maquinas(equipos)
        return equipo


def equipo_quitar(ident: str) -> bool:
    with _CANDADO_EQUIPOS:
        equipos = leer_maquinas()
        restantes = [m for m in equipos if m.get("id") != ident]
        if len(restantes) == len(equipos):
            return False
        guardar_maquinas(restantes)
        return True


def equipos_importar() -> int:
    encontrados = hosts_ssh_config()
    with _CANDADO_EQUIPOS:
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
        if nuevos:
            guardar_maquinas(equipos)
        return nuevos


def equipo_por_id(ident: str) -> dict | None:
    return next((m for m in leer_maquinas() if m.get("id") == ident), None)


def equipo_tmux(equipo: dict) -> dict:
    argv = argv_ssh(equipo, ["tmux", "list-sessions", "-F",
                             "#{session_name}\t#{session_attached}\t#{session_windows}"],
                    batch=True)
    try:
        resultado = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"ok": True, "sesiones": [], "aviso": mensaje_ssh_error(str(error))}
    if resultado.returncode != 0:
        return {"ok": True, "sesiones": [],
                "aviso": mensaje_ssh_error(resultado.stderr or resultado.stdout)}
    return {"ok": True, "sesiones": analizar_tmux(resultado.stdout), "aviso": ""}


def equipo_probar(datos: dict) -> dict:
    try:
        equipo = normalizar_maquina(datos)
    except ValueError as error:
        return {"ok": True, "bien": False, "mensaje": str(error)}
    argv = argv_ssh(equipo, ["true"], batch=True)
    try:
        resultado = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"ok": True, "bien": False, "mensaje": mensaje_ssh_error(str(error))}
    if resultado.returncode == 0:
        return {"ok": True, "bien": True, "mensaje": "Conexión correcta."}
    return {"ok": True, "bien": False,
            "mensaje": mensaje_ssh_error(resultado.stderr or resultado.stdout)}


def equipo_abrir(equipo: dict, sesion: str = "") -> dict:
    if sesion:
        nombre = nombre_tmux(sesion)
        argv = argv_ssh(equipo, ["tmux", "new-session", "-A", "-s", nombre])
        titulo = f"tmux · {nombre}"
    else:
        argv = argv_ssh(equipo)
        titulo = f"SSH · {equipo.get('nombre') or equipo.get('host')}"
    term = terminal_crear(titulo, str(Path.home()), argv, "ssh")
    return term.ficha()


# --------------------------------------------------------------------------
# OpenCode y Ollama
# --------------------------------------------------------------------------


def opencode_clave() -> str | None:
    try:
        return json.loads(OPENCODE_CONFIG.read_text("utf-8")).get("password")
    except Exception:
        return None


def http_json(url: str, datos: dict | None = None, cabeceras: dict | None = None,
              tiempo: float = 8.0) -> dict:
    import urllib.error
    import urllib.request

    cuerpo = None
    cab = {"Content-Type": "application/json"}
    cab.update(cabeceras or {})
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
    peticion = urllib.request.Request(url, data=cuerpo, headers=cab,
                                      method="POST" if cuerpo else "GET")
    with urllib.request.urlopen(peticion, timeout=tiempo) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def opencode_vivo() -> dict:
    if not opencode_clave():
        return {"ok": False, "error": "sin clave"}
    partes = urlsplit(OPENCODE)
    host = partes.hostname or "127.0.0.1"
    puerto = partes.port or (443 if partes.scheme == "https" else 80)
    try:
        with socket.create_connection((host, puerto), timeout=0.6):
            pass
        return {"ok": True, "error": ""}
    except OSError:
        return {"ok": False, "error": "sin respuesta"}


def opencode_sesiones() -> dict:
    clave = opencode_clave()
    if not clave:
        return {"ok": False, "error": "No encuentro la clave del servidor de OpenCode."}
    import base64 as _b64

    token = _b64.b64encode(f"opencode:{clave}".encode()).decode()
    try:
        datos = http_json(f"{OPENCODE}/api/session",
                          cabeceras={"Authorization": f"Basic {token}"}, tiempo=6)
    except Exception as error:
        return {"ok": False, "error": f"OpenCode no responde ({error})."}
    lista = datos.get("data") if isinstance(datos, dict) else datos
    sesiones = []
    for s in lista or []:
        if not isinstance(s, dict):
            continue
        tiempo = s.get("time") or {}
        sesiones.append({
            "id": s.get("id"),
            "titulo": s.get("title") or "Sesión sin título",
            "carpeta": (s.get("location") or {}).get("directory") or "",
            "actualizada": (tiempo.get("updated") or 0) / 1000,
            "creada": (tiempo.get("created") or 0) / 1000,
            "ocupada": bool(tiempo.get("busy")) and (not tiempo.get("idle") or tiempo["busy"] > tiempo["idle"]),
            "agente": s.get("agent") or "",
            "modelo": (s.get("model") or {}).get("id") or "",
        })
    sesiones.sort(key=lambda x: x["actualizada"], reverse=True)
    return {"ok": True, "sesiones": sesiones[:80]}


def ollama_modelos() -> dict:
    try:
        datos = http_json(f"{OLLAMA}/api/tags", tiempo=4)
    except Exception as error:
        return {"ok": False, "error": f"Ollama no responde ({error}).", "modelos": []}
    modelos = []
    for m in datos.get("models") or []:
        modelos.append({
            "nombre": m.get("name"),
            "tamano": m.get("size") or 0,
            "familia": (m.get("details") or {}).get("family") or "",
            "parametros": (m.get("details") or {}).get("parameter_size") or "",
            "capacidades": m.get("capabilities") or [],
        })
    return {"ok": True, "modelos": modelos}


# --------------------------------------------------------------------------
# servidor HTTP
# --------------------------------------------------------------------------

DUENO = os.environ.get("TIMON_DUENO", "").strip()

SISTEMA_IA = (
    "Eres la IA local de Timón, una cabina de trabajo"
    + (f" en el escritorio de {DUENO}" if DUENO else "") + ". "
    "Respondes en español, breve y concreto, sin relleno ni disculpas. "
    "Cuando te pidan un plan, devuelve solo una lista de pasos, una por línea, "
    "empezando con '- ' y sin numeración ni texto extra."
)


class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Timon/1.0"

    # -- salidas ---------------------------------------------------------
    def _cabeceras(self, estado: int, tipo: str, largo: int | None = None,
                   extra: dict | None = None) -> None:
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        if largo is not None:
            self.send_header("Content-Length", str(largo))
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()

    def responder_json(self, datos, estado: int = 200) -> None:
        cuerpo = json_seguro(datos)
        self._cabeceras(estado, "application/json; charset=utf-8", len(cuerpo),
                        {"Cache-Control": "no-store"})
        self.wfile.write(cuerpo)

    def responder_error(self, mensaje: str, estado: int = 400) -> None:
        self.responder_json({"ok": False, "error": mensaje}, estado)

    # -- acceso desde el iPhone ------------------------------------------
    def _autorizado(self) -> bool:
        if not CLAVE_WEB:
            return True
        ruta = urlsplit(self.path).path
        if ruta in RUTAS_PUBLICAS:
            return True
        if self._galleta_valida():
            return True
        consulta = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
        intento = (consulta.get("clave") or [""])[0]
        if intento and hmac.compare_digest(intento, CLAVE_WEB):
            parametros = {k: v for k, v in consulta.items() if k != "clave"}
            limpia = urlencode(parametros, doseq=True)
            destino = ruta + (("?" + limpia) if limpia else "")
            self.send_response(303)
            self.send_header("Location", destino)
            self.send_header(
                "Set-Cookie",
                f"timon_web={CLAVE_WEB}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False
        self._pedir_clave(ruta, bool(intento))
        return False

    def _galleta_valida(self) -> bool:
        for parte in (self.headers.get("Cookie") or "").split(";"):
            if "=" not in parte:
                continue
            nombre, valor = parte.strip().split("=", 1)
            if nombre == "timon_web" and hmac.compare_digest(valor, CLAVE_WEB):
                return True
        return False

    def _manifest_web(self) -> None:
        try:
            datos = json.loads((PUBLICO / "manifest.webmanifest").read_text("utf-8"))
        except Exception:
            datos = {"name": "Timón", "short_name": "Timón", "start_url": "/",
                     "display": "standalone"}
        if CLAVE_WEB and self._galleta_valida():
            datos["start_url"] = f"/?clave={CLAVE_WEB}"
        cuerpo = json_seguro(datos)
        self._cabeceras(200, "application/manifest+json; charset=utf-8", len(cuerpo),
                        {"Cache-Control": "no-store"})
        self.wfile.write(cuerpo)

    def _pedir_clave(self, ruta: str, fallo: bool = False) -> None:
        if ruta.startswith("/api/") or ruta.startswith("/ver/"):
            self.responder_error("Acceso no autorizado", 401)
            return
        aviso = "Clave incorrecta. Vuelve a mirar la que muestra Timón." if fallo else \
            "Escribe la clave que muestra Timón en el ordenador."
        cuerpo = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Timón · acceso</title>
<style>
body {{ margin:0; min-height:100vh; display:grid; place-items:center;
  background:#f4eee3; color:#2c1b14; font-family:system-ui,-apple-system,sans-serif; }}
main {{ width:min(340px,88vw); background:#fffdf8; border:1px solid #e3d6c1;
  border-radius:18px; padding:26px 24px; box-shadow:0 26px 60px -40px #3a0a08; }}
h1 {{ margin:0 0 6px; font-size:26px; color:#500000; }}
p {{ margin:0 0 16px; font-size:13px; color:#7b6a58; line-height:1.55; }}
input {{ width:100%; height:44px; padding:0 12px; border:1px solid #d8cbb6;
  border-radius:10px; background:#f8f1e5; font-size:16px; }}
button {{ width:100%; height:44px; margin-top:12px; border:0; border-radius:10px;
  background:#500000; color:#fff7ea; font-size:14px; font-weight:600; }}
</style></head><body><main>
<h1>Timón</h1>
<p>{aviso}</p>
<form method="get" action="{quote(ruta, safe='/')}">
  <input name="clave" type="password" autofocus autocomplete="current-password" placeholder="Clave de acceso">
  <button type="submit">Entrar</button>
</form>
</main></body></html>"""
        datos = cuerpo.encode("utf-8")
        self._cabeceras(200, "text/html; charset=utf-8", len(datos),
                        {"Cache-Control": "no-store"})
        self.wfile.write(datos)

    def _sse_inicio(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def _sse(self, datos: dict) -> bool:
        try:
            self.wfile.write(b"data: " + json_seguro(datos) + b"\n\n")
            self.wfile.flush()
            return True
        except (BrokenPipeError, ConnectionResetError, OSError):
            return False

    # -- GET -------------------------------------------------------------
    def do_GET(self) -> None:
        ruta = urlsplit(self.path).path
        if not self._autorizado():
            return
        try:
            if ruta == "/manifest.webmanifest":
                self._manifest_web()
                return
            if ruta.startswith("/api/"):
                self._get_api(ruta)
                return
            if ruta.startswith("/ver/"):
                self._ver_compartida(ruta[5:])
                return
            self._estatico(ruta)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:
            log("GET", ruta, "→", error)
            try:
                self.responder_error(f"Fallo interno: {error}", 500)
            except Exception:
                pass

    def _get_api(self, ruta: str) -> None:
        if ruta == "/api/estado":
            self.responder_json({
                "ok": True,
                "version": "1.1",
                "puerto": PUERTO,
                "python": sys.version.split()[0],
                "ollama": ollama_modelos(),
                "opencode": opencode_vivo(),
                "opencode_url": OPENCODE,
                "voz": {"local": WHISPER.exists(), "modelo": WHISPER_MODELO},
                "casa": str(Path.home()),
            })
            return

        if ruta == "/api/tareas":
            self.responder_json({"ok": True, "tareas": tareas_lista()})
            return

        if ruta == "/api/terminales":
            self.responder_json({"ok": True, "terminales": terminales_lista()})
            return

        if ruta == "/api/equipos":
            self.responder_json({"ok": True, "equipos": leer_maquinas()})
            return

        if ruta == "/api/ia/modelos":
            self.responder_json(ollama_modelos())
            return

        if ruta == "/api/opencode/sesiones":
            self.responder_json(opencode_sesiones())
            return

        if ruta == "/api/voz/estado":
            self.responder_json({"ok": True, "local": WHISPER.exists(),
                                 "modelo": WHISPER_MODELO})
            return

        if ruta == "/api/flujo":
            self._flujo_global()
            return

        m = re.fullmatch(r"/api/terminales/([A-Za-z0-9]+)/flujo", ruta)
        if m:
            self._flujo_terminal(m.group(1))
            return

        self.responder_error("Ruta no encontrada", 404)

    def _flujo_terminal(self, tid: str) -> None:
        with _candado_terminiales:
            term = _terminiales.get(tid)
        if not term:
            self.responder_error("Esa terminal no existe", 404)
            return
        cola = term.suscribir()
        self._sse_inicio()
        try:
            historial, secuencia = term.instantanea()
            if not self._sse({"tipo": "listo", "id": tid,
                              "historial": historial, "n": secuencia,
                              "viva": term.viva, "codigo": term.codigo}):
                return
            if not term.viva:
                self._sse({"tipo": "fin", "id": tid, "codigo": term.codigo})
                return
            while True:
                try:
                    evento = cola.get(timeout=15)
                except queue.Empty:
                    if not self._sse({"tipo": "latido"}):
                        return
                    continue
                if not self._sse(evento):
                    return
                if evento.get("tipo") == "fin":
                    return
        finally:
            term.desuscribir(cola)

    def _flujo_global(self) -> None:
        self._sse_inicio()
        cola: queue.Queue = queue.Queue(maxsize=6000)
        with _candado_globales:
            _globales.append(cola)
        try:
            with _candado_terminiales:
                terminales = list(_terminiales.values())
            cortes: dict[str, int] = {}
            for term in terminales:
                historial, secuencia = term.instantanea()
                cortes[term.id] = secuencia
                if not self._sse({"tipo": "listo", "id": term.id,
                                  "historial": historial, "n": secuencia,
                                  "viva": term.viva, "codigo": term.codigo}):
                    return
            while True:
                try:
                    evento = cola.get(timeout=15)
                except queue.Empty:
                    if not self._sse({"tipo": "latido"}):
                        return
                    continue
                if (evento.get("tipo") == "salida"
                        and evento.get("n", 0) <= cortes.get(evento.get("id"), -1)):
                    continue
                if not self._sse(evento):
                    return
        finally:
            with _candado_globales:
                if cola in _globales:
                    _globales.remove(cola)

    # -- POST / PATCH / DELETE ------------------------------------------
    def do_POST(self) -> None:
        ruta = urlsplit(self.path).path
        if not self._autorizado():
            return
        try:
            if ruta == "/api/voz":
                self._transcribir()
                return
            if ruta == "/api/ia/chat":
                self._ia_chat()
                return
            datos = leer_json_cuerpo(self)
            self._post_api(ruta, datos)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except ValueError as error:
            self.responder_error(str(error), 400)
        except Exception as error:
            log("POST", ruta, "→", error)
            try:
                self.responder_error(f"Fallo interno: {error}", 500)
            except Exception:
                pass

    def _post_api(self, ruta: str, datos: dict) -> None:
        if ruta == "/api/tareas":
            titulo = str(datos.get("titulo", "")).strip()
            if not titulo:
                raise ValueError("La tarea necesita un título.")
            with _candado_tareas:
                tarea = _normalizar_tarea({
                    "titulo": titulo,
                    "proyecto": datos.get("proyecto", ""),
                    "nota": datos.get("nota", ""),
                    "pasos": datos.get("pasos", []),
                })
                tarea["id"] = "ta" + uuid.uuid4().hex[:6]
                _tareas.insert(0, tarea)
                _guardar_tareas()
            self.responder_json({"ok": True, "tarea": tarea})
            return

        m = re.fullmatch(r"/api/tareas/([A-Za-z0-9]+)", ruta)
        if m and self.command == "POST":
            # edición por POST para simplificar clientes
            self._editar_tarea(m.group(1), datos)
            return

        if ruta == "/api/terminales":
            titulo = str(datos.get("titulo", "")).strip()
            cwd = str(datos.get("cwd", "") or Path.home())
            argv = datos.get("argv") or None
            if argv is not None and (not isinstance(argv, list) or not argv):
                raise ValueError("argv debe ser una lista de textos.")
            if argv:
                argv = [str(a) for a in argv]
            origen = str(datos.get("origen", "shell"))
            term = terminal_crear(titulo, cwd, argv, origen)
            self.responder_json({"ok": True, "terminal": term.ficha()})
            return

        m = re.fullmatch(r"/api/terminales/([A-Za-z0-9]+)/entrada", ruta)
        if m:
            with _candado_terminiales:
                term = _terminiales.get(m.group(1))
            if not term:
                self.responder_error("Esa terminal no existe", 404)
                return
            if not term.viva:
                self.responder_error("La terminal ya terminó.", 409)
                return
            datos_entrada = datos.get("datos", "")
            if isinstance(datos_entrada, list):
                datos_entrada = "".join(str(x) for x in datos_entrada)
            try:
                term.escribir(str(datos_entrada))
            except OSError:
                self.responder_error("La terminal ya terminó.", 409)
                return
            self.responder_json({"ok": True})
            return

        m = re.fullmatch(r"/api/terminales/([A-Za-z0-9]+)/tamano", ruta)
        if m:
            with _candado_terminiales:
                term = _terminiales.get(m.group(1))
            if not term:
                self.responder_error("Esa terminal no existe", 404)
                return
            term.redimensionar(int(datos.get("cols", 80)), int(datos.get("filas", 24)))
            self.responder_json({"ok": True})
            return

        m = re.fullmatch(r"/api/terminales/([A-Za-z0-9]+)/titulo", ruta)
        if m:
            with _candado_terminiales:
                term = _terminiales.get(m.group(1))
            if not term:
                self.responder_error("Esa terminal no existe", 404)
                return
            term.titulo = str(datos.get("titulo", term.titulo))[:80]
            self.responder_json({"ok": True, "terminal": term.ficha()})
            return

        if ruta == "/api/opencode/abrir":
            sesion = str(datos.get("id", "")).strip()
            carpeta = str(datos.get("carpeta") or Path.home())
            if not sesion:
                raise ValueError("Falta la sesión.")
            argv = [str(OPENCODE_BIN), "--session", sesion]
            if not OPENCODE_BIN.exists():
                argv = ["opencode", "--session", sesion]
            term = terminal_crear(str(datos.get("titulo") or "OpenCode"), carpeta, argv, "opencode")
            self.responder_json({"ok": True, "terminal": term.ficha()})
            return

        if ruta == "/api/equipos":
            equipo = equipo_guardar(datos)
            self.responder_json({"ok": True, "equipo": equipo, "equipos": leer_maquinas()})
            return

        if ruta == "/api/equipos/importar":
            nuevos = equipos_importar()
            self.responder_json({"ok": True, "nuevos": nuevos, "equipos": leer_maquinas()})
            return

        if ruta == "/api/equipos/probar":
            self.responder_json(equipo_probar(datos.get("maquina") or datos))
            return

        m = re.fullmatch(r"/api/equipos/([A-Za-z0-9]+)/tmux", ruta)
        if m:
            equipo = equipo_por_id(m.group(1))
            if not equipo:
                self.responder_error("Equipo no encontrado", 404)
                return
            self.responder_json(equipo_tmux(equipo))
            return

        m = re.fullmatch(r"/api/equipos/([A-Za-z0-9]+)/abrir", ruta)
        if m:
            equipo = equipo_por_id(m.group(1))
            if not equipo:
                self.responder_error("Equipo no encontrado", 404)
                return
            term = equipo_abrir(equipo, str(datos.get("sesion", "") or ""))
            self.responder_json({"ok": True, "terminal": term})
            return

        self.responder_error("Ruta no encontrada", 404)

    def _editar_tarea(self, tid: str, datos: dict) -> None:
        with _candado_tareas:
            for i, tarea in enumerate(_tareas):
                if tarea.get("id") == tid:
                    _tareas[i] = _normalizar_tarea(datos, tarea)
                    _tareas[i]["id"] = tid
                    _guardar_tareas()
                    self.responder_json({"ok": True, "tarea": _tareas[i]})
                    return
        self.responder_error("Tarea no encontrada", 404)

    def do_PATCH(self) -> None:
        ruta = urlsplit(self.path).path
        if not self._autorizado():
            return
        try:
            datos = leer_json_cuerpo(self)
            m = re.fullmatch(r"/api/tareas/([A-Za-z0-9]+)", ruta)
            if m:
                self._editar_tarea(m.group(1), datos)
                return
            self.responder_error("Ruta no encontrada", 404)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except ValueError as error:
            self.responder_error(str(error), 400)
        except Exception as error:
            log("PATCH", ruta, "→", error)
            try:
                self.responder_error(f"Fallo interno: {error}", 500)
            except Exception:
                pass

    def do_DELETE(self) -> None:
        ruta = urlsplit(self.path).path
        if not self._autorizado():
            return
        try:
            m = re.fullmatch(r"/api/tareas/([A-Za-z0-9]+)", ruta)
            if m:
                with _candado_tareas:
                    antes = len(_tareas)
                    _tareas[:] = [t for t in _tareas if t.get("id") != m.group(1)]
                    if len(_tareas) == antes:
                        self.responder_error("Tarea no encontrada", 404)
                        return
                    _guardar_tareas()
                self.responder_json({"ok": True})
                return
            m = re.fullmatch(r"/api/terminales/([A-Za-z0-9]+)", ruta)
            if m:
                with _candado_terminiales:
                    term = _terminiales.pop(m.group(1), None)
                if not term:
                    self.responder_error("Terminal no encontrada", 404)
                    return
                term.matar()
                self.responder_json({"ok": True})
                return
            m = re.fullmatch(r"/api/equipos/([A-Za-z0-9]+)", ruta)
            if m:
                if not equipo_quitar(m.group(1)):
                    self.responder_error("Equipo no encontrado", 404)
                    return
                self.responder_json({"ok": True, "equipos": leer_maquinas()})
                return
            self.responder_error("Ruta no encontrada", 404)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    # -- IA local --------------------------------------------------------
    def _ia_chat(self) -> None:
        datos = leer_json_cuerpo(self)
        mensaje = str(datos.get("mensaje", "")).strip()
        if not mensaje:
            raise ValueError("Escribe algo primero.")
        modelo = str(datos.get("modelo") or "qwen2.5:3b-instruct")
        historial = datos.get("historial") or []
        mensajes = [{"role": "system", "content": SISTEMA_IA}]
        for turno in historial[-12:]:
            rol = "assistant" if turno.get("rol") == "ia" else "user"
            texto = str(turno.get("texto", ""))[:6000]
            if texto:
                mensajes.append({"role": rol, "content": texto})
        mensajes.append({"role": "user", "content": mensaje})

        import urllib.request

        peticion = urllib.request.Request(
            f"{OLLAMA}/api/chat",
            data=json.dumps({"model": modelo, "messages": mensajes, "stream": True,
                             "options": {"temperature": 0.4}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        self._sse_inicio()
        try:
            with urllib.request.urlopen(peticion, timeout=180) as respuesta:
                for linea in respuesta:
                    linea = linea.strip()
                    if not linea:
                        continue
                    try:
                        trozo = json.loads(linea.decode("utf-8"))
                    except Exception:
                        continue
                    texto = ((trozo.get("message") or {}).get("content") or "")
                    if texto and not self._sse({"tipo": "trozo", "d": texto}):
                        return
                    if trozo.get("done"):
                        break
            self._sse({"tipo": "fin"})
        except Exception as error:
            self._sse({"tipo": "error", "mensaje": f"La IA local no respondió: {error}"})

    # -- dictado local ---------------------------------------------------
    def _transcribir(self) -> None:
        if not WHISPER.exists():
            try:
                sobran = min(int(self.headers.get("Content-Length") or 0), 4 * 1024 * 1024)
                if sobran:
                    self.rfile.read(sobran)
            except (ValueError, OSError):
                pass
            self.close_connection = True
            self.responder_error(
                "El dictado local necesita whisper-ctranslate2 en ~/.local/bin.", 503)
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = 0
        if largo <= 0 or largo > 80 * 1024 * 1024:
            self.responder_error("Audio vacío o demasiado grande.", 400)
            return
        with tempfile.TemporaryDirectory(dir=DATOS, prefix="voz-") as carpeta:
            audio = Path(carpeta) / "dictado.webm"
            restante = largo
            with audio.open("wb") as salida:
                while restante > 0:
                    bloque = self.rfile.read(min(1024 * 1024, restante))
                    if not bloque:
                        break
                    salida.write(bloque)
                    restante -= len(bloque)
            orden = [
                str(WHISPER), str(audio),
                "--model", WHISPER_MODELO,
                "--language", "es",
                "--task", "transcribe",
                "--output_format", "txt",
                "--output_dir", carpeta,
                "--vad_filter", "True",
                "--compute_type", "int8",
                "--threads", str(max(2, min(8, os.cpu_count() or 4))),
                "--initial_prompt",
                "Kathenix, OpenCode, Timón, Laravel, WhatsApp, Venezuela.",
            ]
            try:
                proceso = subprocess.run(orden, capture_output=True, text=True, timeout=240)
            except subprocess.TimeoutExpired:
                self.responder_error("La transcripción tardó demasiado.", 504)
                return
            texto = ""
            salida_txt = Path(carpeta) / "dictado.txt"
            if salida_txt.exists():
                texto = salida_txt.read_text("utf-8", errors="replace").strip()
            if proceso.returncode != 0 and not texto:
                self.responder_error(
                    "No pude transcribir el audio. "
                    + (proceso.stderr or "")[-300:], 500)
                return
            self.responder_json({"ok": True, "texto": texto,
                                 "modelo": WHISPER_MODELO})

    # -- estáticos -------------------------------------------------------
    def _estatico(self, ruta: str) -> None:
        if ruta in ("/", ""):
            ruta = "/index.html"
        relativa = unquote(ruta).lstrip("/")
        destino = (PUBLICO / relativa).resolve()
        try:
            dentro = destino.is_relative_to(PUBLICO.resolve())
        except AttributeError:
            dentro = str(destino).startswith(str(PUBLICO.resolve()) + os.sep)
        if not dentro or not destino.is_file():
            self.responder_error("No encontrado", 404)
            return
        cuerpo = destino.read_bytes()
        tipo = TIPOS.get(destino.suffix.lower(), "application/octet-stream")
        cache = "no-cache" if destino.suffix in {".html", ".js", ".css"} else "public, max-age=86400"
        self._cabeceras(200, tipo, len(cuerpo), {
            "Cache-Control": cache,
            "Content-Security-Policy": (
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self'; font-src 'self'; "
                "frame-ancestors 'self'"),
        })
        self.wfile.write(cuerpo)

    def _ver_compartida(self, tid: str) -> None:
        with _candado_terminiales:
            term = _terminiales.get(tid)
        if not term:
            html = ("<!doctype html><html lang=es><meta charset=utf-8>"
                    "<title>Terminal no encontrada · Timón</title>"
                    "<body style=\"margin:0;min-height:100vh;display:grid;place-items:center;"
                    "background:#f4eee3;color:#241a16;font:15px/1.6 Poppins,system-ui,sans-serif\">"
                    "<main style=\"text-align:center;padding:32px\">"
                    "<p style=\"letter-spacing:.2em;text-transform:uppercase;font-size:11px;"
                    "color:#756657\">Timón</p>"
                    "<h1 style=\"font-family:Georgia,serif;color:#500000;font-size:32px;"
                    "margin:8px 0 12px\">Esta terminal ya no existe</h1>"
                    "<p style=\"color:#6f5f51;max-width:38ch;margin:0 auto 22px\">"
                    "Se cerró o el servidor se reinició. Las terminales viven en memoria.</p>"
                    "<a href=\"/\" style=\"color:#500000;font-weight:600\">Volver a Timón</a>"
                    "</main>").encode("utf-8")
            self._cabeceras(404, "text/html; charset=utf-8", len(html),
                            {"Cache-Control": "no-store"})
            self.wfile.write(html)
            return
        html = (PUBLICO / "compartir.html").read_bytes()
        self._cabeceras(200, "text/html; charset=utf-8", len(html),
                        {"Cache-Control": "no-store"})
        self.wfile.write(html)

    def log_message(self, formato: str, *args) -> None:  # silencio selectivo
        if args and str(args[0]).startswith("GET /api"):
            return
        texto = formato % args
        if "clave=" in texto:
            texto = re.sub(r"clave=[^&\s\"]+", "clave=…", texto)
        log("http", texto)


def main() -> None:
    import argparse

    global PUERTO, HOST, CLAVE_WEB
    parser = argparse.ArgumentParser(description="Timón · cabina de trabajo")
    parser.add_argument("--puerto", type=int, default=PUERTO)
    parser.add_argument("--host", default=HOST, help="127.0.0.1 o 0.0.0.0")
    parser.add_argument("--clave", default=CLAVE_WEB,
                        help="Clave para abrir Timón desde otro equipo (iPhone, tablet…)")
    args = parser.parse_args()
    PUERTO, HOST = args.puerto, args.host
    CLAVE_WEB = str(args.clave or "").strip()
    if HOST not in ("127.0.0.1", "localhost", "::1"):
        CLAVE_WEB = CLAVE_WEB or clave_persistente()
        guardar_clave_web(CLAVE_WEB)

    _leer_tareas()
    try:
        servidor = ThreadingHTTPServer((HOST, PUERTO), Manejador)
    except OSError as error:
        print(f"No pude abrir el puerto {PUERTO}: {error}. "
              "¿Ya hay otro Timón corriendo? Prueba ./parar.sh", file=sys.stderr)
        raise SystemExit(1)
    servidor.daemon_threads = True
    if CLAVE_WEB:
        visible = ip_local() or ("127.0.0.1" if HOST == "127.0.0.1" else HOST)
        base = f"http://{visible}:{PUERTO}"
        log(f"Timón en {base} (red local) · clave activa")
        log(f"Acceso desde el iPhone: {base}/?clave={quote(CLAVE_WEB)}")
    else:
        log(f"Timón en http://{'127.0.0.1' if HOST == '0.0.0.0' else HOST}:{PUERTO}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with _candado_terminiales:
            for term in _terminiales.values():
                term.matar()
        servidor.server_close()


if __name__ == "__main__":
    main()
