# Timón · guía rápida

## 1. Arrancar

```bash
cd ~/timon
./run.sh
```

Abre <http://127.0.0.1:8096>. La primera vez verás una tarea de bienvenida y
el estado de Ollama y OpenCode abajo a la izquierda.

Para dejarlo siempre encendido, con lanzador y el comando `timon`:

```bash
./instalar.sh
```

Desde entonces, en cualquier terminal:

```bash
timon            # abre la cabina
timon terminal   # terminal a pantalla completa
timon estado     # servicio y memoria
timon parar      # lo detiene
```

Crea el servicio de usuario `timon.service` (arranca con la sesión y se
reinicia si falla) y un lanzador **Timón** en el menú de aplicaciones que abre
la cabina en modo ventana. Logs: `journalctl --user -u timon -f`.

Para la red local: `./run.sh --host 0.0.0.0`, y desde el móvil
`http://<ip-del-equipo>:8096`.

## 2. Terminales

- **+** abre una pestaña. Puedes ponerle nombre, carpeta y un comando
  (`htop`, `ssh servidor`, `python3 -i`…). Si dejas el comando vacío, abre tu
  shell.
- **Separadas** muestra una terminal cada vez; **Juntas** las pone todas en
  rejilla. La elección se recuerda.
- **Compartir** copia el enlace `/ver/<id>`: se abre en otra ventana o en el
  móvil y se ve en vivo, en solo lectura.
- **Enfocar** (o `Ctrl+Shift+F`) quita rail, cabecera, pestañas y título: la
  terminal ocupa la ventana entera. Se sale con el botón flotante o el mismo
  atajo.
- Arrastrar el foco a una pestaña y escribir funciona como en cualquier
  terminal. `Ctrl+Shift+C` / `Ctrl+Shift+V` siguen siendo los del navegador.

## 3. Tareas

- Escribe y pulsa Enter. El micrófono dicta directamente en el campo.
- El círculo de la izquierda marca la tarea como hecha (se tacha).
- **Paso** añade subtareas; el progreso se calcula solo.
- El reloj la pone **en curso**.
- El botón **+** junto a Añadir abre una tarea con proyecto y nota; el lápiz
  edita título, proyecto y nota de una tarea ya creada.
- La papelera borra (con confirmación).

## 4. Dictado

El botón **Dictar** de la cabecera (en Tareas y en IA local) abre la barra
inferior; en el campo de nueva tarea y en el chat hay además su propio micrófono.

- **Navegador**: usa el reconocimiento de Chrome (español, en vivo). Añade
  comas y puntos según las pausas si la casilla **Puntos** está marcada.
- **Local**: graba y transcribe con Whisper en el equipo. No sale nada a
  internet. Necesita `whisper-ctranslate2`; el modelo se cambia con
  `TIMON_WHISPER_MODELO=medium`.
- **Corrección** arregla mayúsculas, espacios y marcas conocidas.
- **Copiar** deja el texto en el portapapeles; **Insertar** lo pone en el
  último campo en el que estabas.

## 5. IA local

La pestaña **IA local** habla con Ollama en `127.0.0.1:11434`. Si está parado:

```bash
docker start ollama        # si lo tienes en Docker
# o:  ollama serve
```

El selector de modelo se llena con lo que tengas (`ollama list`). Las
respuestas con viñetas muestran **Añadir N tareas**.

## 6. OpenCode

La pestaña **OpenCode** lee las sesiones del servidor que ya usas
(`127.0.0.1:49374`) con la clave de `~/.config/opencode/service.json`.

- **Abrir aquí**: crea una pestaña con `opencode --session <id>` en la carpeta
  de la sesión.
- **Web**: abre la interfaz web de OpenCode en otra ventana.
- **Nueva sesión**: abre `opencode` a secas.

## 7. Si algo falla

| Síntoma | Causa probable |
| --- | --- |
| «Ollama: detenido» | Arranca Ollama; el resto de la cabina sigue funcionando. |
| «OpenCode: sin clave» | No existe `~/.config/opencode/service.json` o no tiene `password`. |
| El dictado del navegador no pide permiso | Chrome bloquea el micrófono en `http://` que no sea localhost; usa `127.0.0.1` o el motor local. |
| Una terminal se queda muda | El proceso terminó: revisa el aviso de la pestaña y ciérrala. |
| Quiero empezar de cero en tareas | Borra `data/tareas.json` con el servidor parado. |

## 8. Desinstalar

```bash
systemctl --user disable --now timon
rm ~/.config/systemd/user/timon.service
```
