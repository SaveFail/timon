#!/usr/bin/env python3
"""Equipos SSH de Timón, compartidos por la app nativa y la web.

Solo utilidades puras: leer y guardar `data/maquinas.json`, interpretar
`~/.ssh/config`, construir la orden de `ssh`, validar nombres de tmux y traducir
errores. No guarda contraseñas ni abre procesos.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DATOS = Path(os.environ.get("TIMON_DATOS", RAIZ / "data"))
CASA = Path.home()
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
    m["id"] = str(m.get("id") or datos.get("id") or ("mq" + uuid.uuid4().hex[:6]))
    return m


def hosts_ssh_config(ruta: Path | str | None = None) -> list[dict]:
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
