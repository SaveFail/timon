# Timón

**Una aplicación de escritorio, no una web.** Terminales reales, tareas con
progreso, OpenCode e IA local en una ventana nativa de GTK3 con VTE. Sin
navegador, sin Electron y sin servidores de por medio.

**[Guía de instalación y uso](INSTALACION.md)** · [Guía rápida](LEEME.md) · [Qué hace](#qué-hace) · [Ventajas](#ventajas)

<img src="capturas/01-terminal.png" alt="Timón con terminal real, pestañas y barra de chat" width="880">
<img src="capturas/03-tareas.png" alt="Tareas por procesos, con pasos y progreso" width="880">

## Qué hace

- **Terminal de verdad.** VTE, el mismo motor de las terminales de GNOME:
  `vim`, `htop`, `ssh`, colores y TUI funcionan igual que en una consola.
- **Pestañas** para varias terminales, cerrar cada una y crear otras con
  `Ctrl+Shift+T`.
- **Dos terminales a la vez**: modo dividido en horizontal o vertical. En
  pantalla completa se ven las dos a la vez.
- **Barra de chat de la terminal**: escribe o dicta y **Enter** envía la
  instrucción a la terminal activa (shell, `opencode` o cualquier TUI), como si
  la tecleases. Muestra el destino y mantiene el foco para seguir escribiendo.
- **Barra lateral plegable** con `Ctrl+B` o el botón del menú.
- **Pantalla completa** con `F11` o `Ctrl+Shift+F`: desaparecen el rail, la
  cabecera, las pestañas y el título; queda la terminal sola. Se sale con el
  botón flotante o el mismo atajo.
- **Tareas por procesos**: pasos, proyecto, nota y progreso. El botón
  **Continuar** completa el paso actual y abre el chat elegido con el siguiente
  paso y una petición de recomendaciones. En los detalles de la tarea se elige
  **IA** (recomendar), **OpenCode** (ejecutar cambios) o **Terminal** (copiar el
  prompt). Se tachan al cerrarlas y todo se guarda en `data/tareas.json`.
- **OpenCode**: lista las conversaciones del servidor local y las abre en una
  pestaña con `opencode --session`.
- **Equipos por SSH**: guarda tus máquinas (host, usuario, puerto y clave),
  importa los `Host` de `~/.ssh/config`, abre una terminal en cada una y lista,
  crea o retoma sus **sesiones tmux** desde la misma ventana. Nada de contraseñas
  guardadas: usa tus claves y tu agente SSH.
- **Timón en el iPhone**: `timon web iphone` sirve la misma cabina en la red
  local con clave, QR y un modo app (PWA) que se añade a la pantalla de inicio.
  Incluye tareas, terminales con barra de teclas, OpenCode, Equipos y la IA local.
- **IA local**: chat con los modelos de Ollama, en streaming. Las respuestas con
  viñetas se convierten en tareas con un botón.
- **Dictado local**: graba con el micrófono y transcribe con Whisper; el texto
  corregido se inserta en el campo que estabas usando o se copia al portapapeles.
- **Personalización en vivo**: colores, tipografías, tamaños, densidad, ancho de
  la barra, imagen de la barra, paleta del terminal y distribución. Todo con
  vista previa y guardado automático.
- **Aviso flotante** abajo a la izquierda: solo para las preguntas de la IA
  (se responden ahí con botones, o escribiendo/dictando y Enter; Abrir la da por
  atendida y lleva al chat) y los recordatorios.
- **Tareas terminadas en la barra lateral**: debajo de OpenCode, las últimas
  tareas cerradas con ✓, su proyecto y cuánto hace que se cerraron. Cada fila
  abre Tareas; se refresca sola y con ↻ relee `data/tareas.json`.

## Ventajas

- **Una sola ventana**: terminal real, tareas con progreso, IA local, sesiones
  de OpenCode y equipos remotos por SSH, sin navegador ni cambios de aplicación.
- **Ligera**: unos 100 MB de RAM; sin Electron ni servidor web.
- **Local**: la IA en Ollama, el dictado en Whisper y las tareas en un JSON tuyo.
  Sin cuenta, sin nube, sin telemetría.
- **Se maneja hablando o escribiendo**: la barra de chat teclea por ti en la
  terminal activa, con dictado, y no rompe comandos.
- **Nada se ejecuta solo**: la IA propone y tú pulsas Ejecutar.
- **A tu gusto**: cuatro temas, tipografías, densidad, barra lateral y dos
  terminales juntas.

Las pantallas de cada parte, con el paso a paso, están en la
**[guía de instalación y uso](INSTALACION.md)**.

## Lo que no hace

- No abre el navegador. La versión web del principio del proyecto sigue
  disponible como extra (`timon web`), pero esta app no la necesita.
- Las terminales viven en memoria: al cerrar la aplicación se terminan. Las
  tareas sí persisten.
- No hay usuarios ni contraseñas: es una app de escritorio para tu equipo.
- El dictado es local (Whisper). El dictado con Google solo existe en la
  versión web opcional.
- La personalización cambia colores, letras, densidades, barra y división de
  terminales; no es un editor de arrastrar y soltar cada panel a cualquier sitio.
- La app nativa no corre en iPhone ni iPad: para eso está `timon web iphone`, que
  se instala como PWA desde Safari (no pasa por la App Store).
- El aviso de preguntas se oculta en pantalla completa para no tapar las terminales.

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
timon equipos    # abre la vista de equipos por SSH
timon web iphone # sirve Timón para el iPhone con clave y QR
timon estado     # dependencias, servicios y memoria
timon parar      # la cierra
```

También se puede arrancar sin instalar: `./run.sh`.

Requisitos, IA local, dictado, cada pantalla explicada y solución de problemas:
**[guía de instalación y uso](INSTALACION.md)**.

## Atajos

| Tecla | Qué hace |
| --- | --- |
| `Ctrl` + `Shift` + `T` | Nueva terminal |
| `Ctrl` + `Shift` + `W` | Cerrar la terminal actual |
| `Ctrl` + `Shift` + `D` | Dos terminales juntas (dividir o volver a pestañas) |
| `Ctrl` + `B` | Ocultar o mostrar la barra lateral |
| `Ctrl` + `Shift` + `F` o `F11` | Pantalla completa (entrar o salir) |
| `Alt` + `1…5` | Terminal, Tareas, IA, OpenCode, Equipos |
| `Ctrl` + `Page Up/Down` | Cambiar de pestaña |
| `Alt` + `←/→` | Cambiar de pestaña (también a pantalla completa) |

## Personalización

El botón de la paleta en la cabecera (o `timon personalizar`) abre un panel que
se aplica **al momento**:

- Temas de un clic: Timón, Noche, Papel y Contraste.
- Colores de fondo, tarjetas, texto, acento, vino, botones y terminal.
- Tipografía y tamaño de la interfaz y de la terminal.
- Paleta de sintaxis del terminal: Timón, Gruvbox, Solarized o Claro.
- Densidad, ancho y lado de la barra lateral, y si se muestra.
- Distribución: pestañas, dos terminales lado a lado o arriba/abajo.
- Imagen de la barra lateral (se oscurece para mantener la lectura).
- Vista previa dentro del panel y en la propia ventana.

La configuración se guarda en `data/config.json` y se conserva entre sesiones.
No hay que reiniciar.

## Aviso de preguntas y recordatorios

Abajo a la izquierda aparece un aviso cuando la **IA termina con una pregunta**:
las opciones se responden ahí mismo con botones y **se envían al chat**; si
prefieres otra respuesta, escribe o dicta en la barra del aviso y pulsa **Enter**
(equivale a pulsar Enviar). **Abrir** da la pregunta por atendida —el aviso
desaparece y no vuelve— y lleva a la pantalla del chat con la pregunta
preparada.

El aviso se puede **arrastrar** desde el asa ⋮⋮ a cualquier parte de la ventana
(la posición se guarda). La **X** lo quita y la campana de la cabecera lo vuelve
a mostrar. El botón de **reloj** programa un recordatorio: cierra el aviso y lo
reabre a los minutos que indiques (1–180).

Las preguntas se guardan en `data/decisiones.json`. Una entrada con `respuesta`
o `atendida` ya no se muestra:

```json
[{"id": "d1", "pregunta": "¿Aplico el cambio?", "opciones": ["Sí", "No"],
  "vista": "ia", "origen": "externo"}]
```

## Barra de chat de la terminal

Debajo de las terminales hay una barra con la etiqueta del destino (**→ Terminal
1**, **→ Shell**…), un campo de texto y los botones de **micrófono** y **Enviar**.
Lo que escribas o dictes se teclea en la terminal activa al pulsar **Enter**, tal
cual como si lo escribieras a mano: sirve para el shell, para `opencode` o para
cualquier TUI. El foco se queda en la barra, así que puedes mandar varias
instrucciones seguidas. Con dos terminales juntas, el destino es la que tenga el
foco. Sigue disponible en pantalla completa, que es donde más se usa.

## Tareas terminadas en la barra lateral

Debajo de **OpenCode**, la barra lateral muestra la sección **TERMINADAS**: las
cuatro últimas tareas de Timón cerradas (✓), con su tiempo relativo y su proyecto
en el tooltip. Cada fila abre Tareas; **Ver tareas** hace lo mismo y el ↻ relee
`data/tareas.json` (útil si otra ventana o la versión web las cambia). La lista se
recalcula sola al marcar o cerrar una tarea y cada 40 segundos, y solo se muestra
con la barra visible y la ventana de 900 px o más de ancho.

## Sesiones de OpenCode

La vista **OpenCode** (menú lateral) lista ahora «Tareas de OpenCode»: las
sesiones del servidor local con su estado (**EN CURSO** / **TERMINADA**), la
carpeta, el modelo y el progreso de sus `todowrite`. **Abrir** las lanza con
`opencode --session`. Se refresca al entrar y cada 30 segundos mientras esa vista
está abierta.

Para que esa lista no se duplique dentro del CLI, la barra lateral de OpenCode y
las pestañas de sesión se dejan en **automático** (`"session": {"sidebar": "auto"}`
y `"tabs": {"mode": "auto"}` en `~/.config/opencode/cli.json`). Es una preferencia
del usuario: no las ocultes ni las desactives.

## Equipos por SSH

La vista **Equipos** convierte a Timón en una cabina para varias máquinas:

- **Añadir equipo** pide nombre, host o IP, usuario, puerto y, si hace falta, la
  clave privada. También puedes **Importar `~/.ssh/config`**: trae los `Host` que
  ya usas en la terminal, con su `HostName`, `User`, `Port` e `IdentityFile`.
- **Probar conexión** comprueba la clave en segundo plano sin abrir ventanas.
- **Terminal** abre una pestaña VTE con `ssh` interactivo en ese equipo. Si el
  servidor pide contraseña, se escribe ahí mismo.
- **Sesiones tmux** consulta `tmux list-sessions` por SSH y muestra cada sesión
  con sus ventanas y si está en uso. **Enganchar** entra con
  `tmux new-session -A -s <sesión>`: si existe, se retoma donde estaba.
- Escribe un nombre y pulsa **Abrir tmux** para crear una sesión nueva (o
  retomar la que tenga ese nombre) y así dejar un CLI remoto vivo aunque cierres
  Timón: al volver, la sesión sigue allí.

Los equipos se guardan en `data/maquinas.json`. **No se guardan contraseñas**:
solo host, usuario, puerto y ruta de clave; la autenticación la resuelven `ssh`,
tu agente y `~/.ssh`. En la barra lateral aparece un acceso rápido **EQUIPOS** con
las primeras cuatro máquinas; un clic abre su terminal.

## IA local: DeepSeek sin censura y modo tareas

En Ollama está instalado **`huihui_ai/deepseek-r1-abliterated:14b`**, una versión
*abliterated* de DeepSeek-R1 (9 GB, Q4). Es un modelo de la comunidad con los
filtros de rechazo reducidos: puede responder temas que el modelo original evita.
Corre en CPU; es más lento que un modelo pequeño, pero razona y escribe código.

En otro equipo:

```bash
docker exec ollama ollama pull huihui_ai/deepseek-r1-abliterated:14b
```

En **IA local** aparece en el selector y Timón lo prefiere si está disponible.
Con **Modo tareas** activado (por defecto), puedes pedirle trabajo, no solo
preguntas:

- El modelo propone **una acción** por respuesta: un comando (`bash`) o escribir
  un archivo, con su explicación.
- Timón muestra una tarjeta con el comando o la ruta. **Nada se ejecuta hasta que
  pulses Ejecutar**; Cancelar la descarta.
- Al ejecutar, el resultado se añade al chat y se le devuelve al modelo para que
  proponga el siguiente paso. Cada paso vuelve a pedir confirmación.
- Los comandos corren con tu usuario y en la carpeta indicada. Revisa siempre la
  tarjeta antes de aceptar.

Ejemplos: «crea un script en ~/bin/saluda.sh que salude y dale permisos»,
«revisa qué ocupa espacio en ~/Descargas y propón qué borrar», «hazme una web
simple en ~/web y ábrela».

Si el modelo 14B te resulta lento, instala la versión 8B y selecciónala:

```bash
docker exec ollama ollama pull huihui_ai/deepseek-r1-abliterated:8b
```

OpenCode también lo ve como `ollama/huihui_ai/deepseek-r1-abliterated:14b`; el
botón **Continuar → OpenCode** de un proceso usa ese modelo local.

## Consumo

La app completa ronda **90–100 MB de RAM** (GTK + VTE + Python), sin ningún
proceso de Chromium. `timon estado` muestra lo que ocupa en ese momento.
La versión web, si se abre con `timon web`, sí usa el navegador.

## Datos

- `data/tareas.json`: tareas, pasos, proyectos y notas. Es el mismo archivo que
  usa la versión web, así que las tareas se comparten.
- `data/config.json`: apariencia, tipografías, barra y distribución.
- `data/decisiones.json`: preguntas pendientes que alimentan el aviso.
- `data/maquinas.json`: equipos SSH (host, usuario, puerto y clave; sin contraseñas).
- `data/web.json`: clave de acceso del modo iPhone. Es un secreto: no lo publiques.
- Las grabaciones de dictado van a un archivo temporal que se borra al
  transcribir.

## Timón en el iPhone (versión web)

La app nativa es GTK: no corre en iOS. Para el iPhone, Timón sirve la misma
cabina como **PWA** (web que se instala en la pantalla de inicio) desde tu
equipo. El servidor, las terminales, los archivos y la IA siguen en el
ordenador; el iPhone solo muestra y controla.

```bash
timon web iphone   # red local + clave + QR para el iPhone
timon web parar    # detiene el servidor
timon web logs     # sigue el registro
```

1. Ejecuta `timon web iphone` en el ordenador. Se abre una página con un **QR**.
2. Escanéalo con la cámara del iPhone (o abre la dirección en Safari). La
   primera vez pedirá la clave; va incluida en el enlace del QR.
3. En Safari: **Compartir → Añadir a pantalla de inicio**. Queda a pantalla
   completa, con su icono y sin barra del navegador.

Qué puedes hacer desde el iPhone:

- **Tareas** con pasos y progreso.
- **Terminales** reales con una barra de teclas para iPhone (`Esc`, `Tab`,
  flechas, `Ctrl+C`, `Ctrl+D`…) y un campo para escribir comandos.
- **Equipos por SSH**: abrir terminales y sesiones tmux en tus otras máquinas.
- **OpenCode** e **IA local** (la IA corre en el ordenador, no en el iPhone).
- **Dictado** con el micrófono de Safari (Google) o el dictado local si está
  disponible en el servidor.

Seguridad: al activar el modo iPhone el servidor escucha en la red local y
exige una clave aleatoria guardada en `data/web.json`. La dirección del QR
incluye esa clave: no la compartas. No abras el puerto a Internet sin HTTPS o
una VPN (por ejemplo Tailscale); para usarlo fuera de casa, Tailscale en el
iPhone y en el ordenador es lo más simple.

La versión web también sirve para compartir una terminal por enlace
(`timon web` en local) y para el dictado en vivo con Google.

## Cómo está hecho

```
timon-gtk.py       la aplicación (GTK3, VTE, tareas, IA, dictado y avisos)
timon-gtk.css      el tema base; encima se aplica data/config.json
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

Ahora mismo pasan 26 de 26 en las pruebas de humo y 40 de 40 en la parte nativa.

## Licencia

MIT. Poppins, Story Master Display y JetBrains Mono se distribuyen con sus
licencias OFL en `public/fuentes/`.
