# Timón

Lo hice porque tenía las tareas en una ventana, la terminal en otra y el modelo
en una tercera. Timón las junta en una sola pantalla, en castellano y sin que
nada salga del equipo.

Las tareas viven en un archivo local, las terminales son PTY de verdad y la IA
es cualquier modelo que tengas descargado en Ollama. También lee las sesiones de
OpenCode y las abre como una pestaña más.

<img src="capturas/tareas.png" alt="Tareas con pasos y progreso" width="820">
<img src="capturas/terminales.png" alt="Dos terminales en disposición juntas" width="820">
<img src="capturas/terminal-completa.png" alt="Terminal a pantalla completa, sin cabecera ni pestañas" width="820">

## Qué hace

- **Tareas con pasos**: cada una lleva proyecto, nota y subtareas; el progreso se
  calcula solo y las terminadas quedan tachadas en su sitio.
- **Terminales reales** (PTY, no una simulación): `vim`, `htop`, `ssh` y cualquier
  TUI funcionan como en una consola.
- **Varias a la vez**, en dos disposiciones: una por pestaña o una rejilla con
  todas en pantalla. La elección se recuerda.
- **Enlace para compartir**: cada terminal tiene una vista de solo lectura en
  `/ver/<id>`, para abrirla en otra ventana o en el móvil.
- **Pantalla completa**: el botón **Enfocar** (o `Ctrl+Shift+F`) esconde el rail,
  la cabecera, las pestañas y el título del panel: queda solo la terminal.
- **OpenCode**: lista las conversaciones del servidor local y las abre con
  `opencode --session <id>` en la carpeta que les corresponde.
- **IA local** con Ollama, en streaming. Las respuestas con viñetas se convierten
  en tareas con un clic.
- **Dictado** con dos motores: el del navegador (Google, en vivo, con comas y
  puntos por pausas) y Whisper local. Hay corrección de marcas y botones para
  copiar o insertar el texto donde estés escribiendo.

## Lo que no hace

- No hay usuarios, contraseñas ni permisos: es para tu equipo, no para un
  servidor compartido.
- Las terminales viven en memoria. Si reinicias el servidor se cierran; las
  tareas sí se guardan.
- No hay app móvil; la vistas compartidas se ven en el navegador del teléfono.
- El dictado del motor «Navegador» lo resuelve Chrome con Google. Todo lo demás
  es local.

## Lo que necesita

- Linux con Chrome o Chromium (el dictado en vivo es de Chrome).
- Python 3.10 o superior. Timón usa solo la biblioteca estándar.
- Opcional: [Ollama](https://ollama.com) con algún modelo (`ollama pull
  qwen2.5:3b-instruct` sirve para empezar).
- Opcional: OpenCode con su servidor en marcha.
- Opcional: `whisper-ctranslate2` en `~/.local/bin` para dictar sin internet.

## Arrancar

```bash
git clone https://github.com/SaveFail/timon.git
cd timon
./run.sh
```

Abre <http://127.0.0.1:8096>. Para dejarlo como servicio de usuario, con lanzador
en el menú de aplicaciones y el comando `timon`:

```bash
./instalar.sh
```

Desde cualquier terminal:

```bash
timon            # arranca si hace falta y abre la cabina como ventana
timon terminal   # abre directo una terminal a pantalla completa
timon estado     # servidor, servicio y memoria
timon parar      # lo detiene
```

Desde el móvil, en la misma red: `./run.sh --host 0.0.0.0` y entra en
`http://<ip-del-equipo>:8096`. Sin contraseña, así que solo en redes de confianza.

Detener: `./parar.sh`. Comprobar que todo responde: `./pruebas.sh`.

## Atajos

| Tecla | Qué hace |
| --- | --- |
| `Alt` + `1…4` | Cambiar de sección |
| `Ctrl` + `Shift` + `F` | Terminal a pantalla completa (entrar o salir) |
| `Ctrl` + `Shift` + `T` | Nueva terminal |
| `Ctrl` + `Shift` + `D` | Abrir el dictado |
| `Esc` | Cerrar el dictado o el diálogo |

## Cómo está hecho

Un servidor HTTP de unas 900 líneas en Python estándar (`servidor.py`) y un
cliente sin framework en `public/`. La terminal del navegador es
[xterm.js](https://xtermjs.org/); el PTY se maneja con `pty`, `select` e `ioctl`,
la salida va por SSE y la entrada por POST.

```
servidor.py          HTTP + PTY + tareas + puentes con Ollama y OpenCode
public/index.html    la cabina
public/app.js        estado, vistas, terminales, dictado
public/estilos.css   papel cálido, vino y latón
public/compartir.*   vista de solo lectura para compartir una terminal
data/tareas.json     tus tareas (no se versiona)
```

El puerto y las direcciones se cambian por entorno:

```bash
TIMON_PUERTO=8097 TIMON_OLLAMA=http://127.0.0.1:11434 ./run.sh
TIMON_OPENCODE=http://127.0.0.1:49374 TIMON_WHISPER_MODELO=medium ./run.sh
```

## Deuda conocida

- Las sesiones de OpenCode que están trabajando se refrescan solo al pulsar
  **Refrescar**.
- El dictado local tarda según el modelo; `small` va bien en CPU, `medium` es más
  preciso y más lento.
- En modo «juntas» con más de cuatro terminales la rejilla pide scroll.

## Licencia

MIT. Poppins, Story Master Display y JetBrains Mono se distribuyen con sus
licencias OFL en `public/fuentes/`.
