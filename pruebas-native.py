#!/usr/bin/env python3
"""Pruebas de la parte nativa que no necesita pantalla (datos y dictado)."""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
os.environ["TIMON_DATOS"] = tempfile.mkdtemp(prefix="timon-pruebas-")
os.environ.setdefault("TIMON_APP_ID", "com.kathenix.timon.pruebas")

spec = importlib.util.spec_from_file_location("timon_gtk", RAIZ / "timon-gtk.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fallos = 0
pruebas = 0

def comprobar(nombre, obtenido, esperado):
    global fallos, pruebas
    pruebas += 1
    if obtenido == esperado:
        print(f"  ok   {nombre}")
    else:
        fallos += 1
        print(f"  FALLA {nombre}\n        esperado: {esperado!r}\n        obtenido: {obtenido!r}")

comprobar("corrige cifras", mod.corregir_dictado("Cuesta 1.99 dolares"), "Cuesta 1.99 dolares")
comprobar("corrige miles", mod.corregir_dictado("11.709,88 Bs"), "11.709,88 Bs")
comprobar("respeta correos", mod.corregir_dictado("escribe a carlos@timon.com"), "Escribe a carlos@timon.com")
comprobar("corrige marcas", mod.corregir_dictado("abre timon y opencode"), "Abre Timón y OpenCode")
comprobar("espacia comas", mod.corregir_dictado("hola,que tal"), "Hola, que tal")
comprobar("dictado terminal sin retoques",
          mod.corregir_dictado_terminal("printf hola > /tmp/opencode/x.txt"),
          "printf hola > /tmp/opencode/x.txt")
comprobar("dictado terminal limpia espacios",
          mod.corregir_dictado_terminal("  git   status  "), "git status")

comprobar("detecta pregunta", mod.extraer_decision("¿Quieres que lo haga?")[0], "¿Quieres que lo haga?")
comprobar("sin pregunta", mod.extraer_decision("Todo listo"), None)
comprobar("opciones numeradas", mod.extraer_decision("¿Qué elijo?\n1. Opción A\n2. Opción B")[1], ["Opción A", "Opción B"])

mod.DECISIONES = Path(os.environ["TIMON_DATOS"]) / "decisiones.json"
mod.guardar_decisiones([{"id": "d1", "pregunta": "¿Sigo?", "opciones": ["Sí", "No"]}])
comprobar("lee decisión", len(mod.cargar_decisiones()), 1)
mod.guardar_decisiones([{"id": "d1", "pregunta": "¿Sigo?", "opciones": ["Sí", "No"], "respuesta": "Sí"}])
comprobar("oculta respondida", len(mod.cargar_decisiones()), 0)

accion = mod.extraer_accion('```accion\n{"tipo":"comando","comando":"echo hola","cwd":"/tmp"}\n```')
comprobar("detecta comando", accion.get("comando") if accion else None, "echo hola")
comprobar("sin acción", mod.extraer_accion("solo texto"), None)
accion_raw = mod.extraer_accion('texto antes\n{"tipo":"comando","comando":"ls -la"}\ntexto después')
comprobar("detecta JSON suelto", accion_raw.get("comando") if accion_raw else None, "ls -la")

maquina = mod.normalizar_maquina({"nombre": "Servidor", "host": "10.0.0.5",
                                  "usuario": "root", "puerto": "2222",
                                  "clave": "~/.ssh/id_ed25519"})
comprobar("equipo normalizado", (maquina["host"], maquina["puerto"], maquina["usuario"]),
          ("10.0.0.5", 2222, "root"))
comprobar("equipo con id", bool(maquina["id"]), True)
try:
    mod.normalizar_maquina({"host": ""})
    comprobar("equipo exige host", "no lanzó", "ValueError")
except ValueError:
    comprobar("equipo exige host", "ValueError", "ValueError")
argv_equipo = mod.argv_ssh(maquina)
comprobar("ssh usa el puerto", "2222" in argv_equipo, True)
comprobar("ssh destino", argv_equipo[-1], "root@10.0.0.5")
argv_tmux = mod.argv_ssh({"host": "x"}, ["tmux", "ls"])
comprobar("ssh remoto pide tty", "-t" in argv_tmux, True)
comprobar("ssh comando remoto", argv_tmux[-2:], ["tmux", "ls"])
comprobar("nombre tmux válido", mod.nombre_tmux("Mi Sesión/ñ"), "Mi-Sesion-n")
comprobar("sin nombre usa timon", mod.nombre_tmux(""), "timon")
sesiones = mod.analizar_tmux("web\t1\t3\napi\t0\t2\n")
comprobar("lee sesiones tmux", [(s["nombre"], s["ventanas"], s["adjunta"]) for s in sesiones],
          [("web", 3, True), ("api", 2, False)])
comprobar("traduce permiso denegado",
          "agente SSH" in mod.mensaje_ssh_error("root@x: Permission denied (publickey)."), True)
comprobar("traduce host desconocido",
          "No encuentro ese host" in mod.mensaje_ssh_error("ssh: Could not resolve hostname x"), True)
comprobar("traduce sin tmux",
          "no tiene tmux" in mod.mensaje_ssh_error("bash: tmux: command not found"), True)
comprobar("traduce sin sesiones",
          "Sin sesiones tmux" in mod.mensaje_ssh_error(
              "error connecting to /tmp/tmux-0/default (No such file or directory)"), True)

cfg_ssh = Path(os.environ["TIMON_DATOS"]) / "ssh_config"
cfg_ssh.write_text("Host servidor\n  HostName 1.2.3.4\n  User root\n  Port 2200\n"
                   "  IdentityFile ~/.ssh/id_ed25519\n\nHost *\n  User nadie\n", "utf-8")
equipos_ssh = mod.hosts_ssh_config(cfg_ssh)
comprobar("lee ssh config", equipos_ssh[0]["host"], "1.2.3.4")
comprobar("puerto de ssh config", equipos_ssh[0]["puerto"], 2200)
comprobar("ignora comodines", len(equipos_ssh), 1)
mod.guardar_maquinas([maquina])
comprobar("persiste equipos", mod.leer_maquinas()[0]["host"], "10.0.0.5")
comprobar("conserva el id del equipo", mod.leer_maquinas()[0]["id"], maquina["id"])

mod.CONFIG = Path(os.environ["TIMON_DATOS"]) / "config.json"
mod.guardar_config({**mod.CFG_DEFECTO, "fondo": "#123456", "tam_ui": 15})
cfg = mod.cargar_config()
comprobar("guarda configuración", cfg["fondo"], "#123456")
comprobar("conserva el resto", cfg["texto"], mod.CFG_DEFECTO["texto"])

tareas = mod.leer_tareas()
comprobar("siembra una tarea", len(tareas), 1)
nueva = mod.normalizar_tarea({"titulo": "Prueba", "proyecto": "Test", "pasos": ["uno", "dos"]})
nueva["id"] = "tprueba"
tareas.append(nueva)
mod.guardar_tareas(tareas)
comprobar("persiste tareas", len(mod.leer_tareas()), 2)
comprobar("pasos", len(mod.leer_tareas()[1]["pasos"]), 2)
try:
    mod.normalizar_tarea({"titulo": ""})
    comprobar("rechaza título vacío", "no lanzó", "ValueError")
except ValueError:
    comprobar("rechaza título vacío", "ValueError", "ValueError")

print(f"\n  {pruebas - fallos} pasan · {fallos} fallan")
sys.exit(1 if fallos else 0)
