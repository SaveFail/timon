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

def comprobar(nombre, obtenido, esperado):
    global fallos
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

print(f"\n  {9 - fallos} pasan · {fallos} fallan")
sys.exit(1 if fallos else 0)
