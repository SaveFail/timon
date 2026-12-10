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
