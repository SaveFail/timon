# Timón

**Una aplicación de escritorio, no una web.** Terminales reales, tareas con
progreso, OpenCode e IA local en una ventana nativa de GTK3 con VTE. Sin
navegador, sin Electron y sin servidores de por medio.

<img src="capturas/nativa-tareas.png" alt="Tareas con pasos y progreso" width="820">
<img src="capturas/nativa-terminal.png" alt="Terminal nativa con pestañas" width="820">
<img src="capturas/nativa-completa.png" alt="Terminal a pantalla completa" width="820">

## Qué hace

- **Terminal de verdad.** VTE, el mismo motor de las terminales de GNOME:
  `vim`, `htop`, `ssh`, colores y TUI funcionan igual que en una consola.
- **Pestañas** para varias terminales, cerrar cada una y crear otras con
  `Ctrl+Shift+T`.
- **Pantalla completa** con `F11` o `Ctrl+Shift+F`: desaparecen el rail, la
  cabecera, las pestañas y el título; queda la terminal sola. Se sale con el
  botón flotante o el mismo atajo.
- **Tareas** con pasos, proyecto, nota y progreso. Se tachan al cerrarlas, las
  hechas se pueden mostrar u ocultar y todo se guarda en `data/tareas.json`.
- **OpenCode**: lista las conversaciones del servidor local y las abre en una
  pestaña con `opencode --session`.
- **IA local**: chat con los modelos de Ollama, en streaming. Las respuestas con
  viñetas se convierten en tareas con un botón.
- **Dictado local**: graba con el micrófono y transcribe con Whisper; el texto
  corregido se inserta en el campo que estabas usando o se copia al portapapeles.

## Lo que no hace

- No abre el navegador. La versión web del principio del proyecto sigue
  disponible como extra (`timon web`), pero esta app no la necesita.
- Las terminales viven en memoria: al cerrar la aplicación se terminan. Las
  tareas sí persisten.
- No hay usuarios ni contraseñas: es una app de escritorio para tu equipo.
- El dictado es local (Whisper). El dictado con Google solo existe en la
  versión web opcional.

## Requisitos

- Linux con GTK3 y VTE:
  ```bash
  sudo apt install python3-gi gir1.2-vte-2.91
  ```
- Python 3.10 o superior.
- Opcional: [Ollama](https://ollama.com) con algún modelo (`ollama pull
  qwen2.5:3b-instruct` sirve para empezar).
- Opcional: OpenCode con su servidor en marcha.
- Opcional: `whisper-ctranslate2` en `~/.local/bin` para el dictado.

## Instalar y abrir

```bash
git clone https://github.com/SaveFail/timon.git
cd timon
./instalar.sh
```

`instalar.sh` copia las tipografías, deja el comando `timon` en
`~/.local/bin` y crea dos lanzadores: **Timón** y **Timón terminal**.

```bash
timon            # abre la aplicación de escritorio
timon terminal   # abre directo en terminal a pantalla completa
timon estado     # dependencias, servicios y memoria
timon parar      # la cierra
```

También se puede arrancar sin instalar: `./run.sh`.

## Atajos

| Tecla | Qué hace |
| --- | --- |
| `Ctrl` + `Shift` + `T` | Nueva terminal |
| `Ctrl` + `Shift` + `W` | Cerrar la terminal actual |
| `Ctrl` + `Shift` + `F` o `F11` | Pantalla completa (entrar o salir) |
| `Alt` + `1…4` | Terminal, Tareas, IA, OpenCode |
| `Ctrl` + `Page Up/Down` | Cambiar de pestaña |
| `Alt` + `←/→` | Cambiar de pestaña (también a pantalla completa) |

## Consumo

La app completa ronda **90–100 MB de RAM** (GTK + VTE + Python), sin ningún
proceso de Chromium. `timon estado` muestra lo que ocupa en ese momento.
La versión web, si se abre con `timon web`, sí usa el navegador.

## Datos

- `data/tareas.json`: tareas, pasos, proyectos y notas. Es el mismo archivo que
  usa la versión web, así que las tareas se comparten.
- Las grabaciones de dictado van a un archivo temporal que se borra al
  transcribir.

## Versión web opcional

El primer Timón era una web local con xterm.js. Se conserva por dos motivos:
compartir una terminal por enlace y el dictado en vivo con Google.

```bash
timon web          # arranca el servidor y abre la versión web
timon web parar
timon web logs
```

No es necesaria para la aplicación nativa.

## Cómo está hecho

```
timon-gtk.py       la aplicación (GTK3, VTE, tareas, IA y dictado)
timon-gtk.css      el tema oscuro cálido
timon              el comando de terminal
instalar.sh        tipografías, comando y lanzadores
servidor.py        la versión web opcional
public/            cliente de la versión web
data/tareas.json   tus tareas (no se versiona)
```

La app no usa dependencias de Python: solo `python3-gi` (Gtk, Vte, GLib, Pango)
y la biblioteca estándar. La IA habla con Ollama por HTTP; OpenCode, con su API
local; el dictado, con `pw-record`/`arecord` y `whisper-ctranslate2`.

## Pruebas

```bash
./pruebas.sh          # servidor web, corrección y parte nativa
python3 pruebas-native.py
```

## Licencia

MIT. Poppins, Story Master Display y JetBrains Mono se distribuyen con sus
licencias OFL en `public/fuentes/`.
