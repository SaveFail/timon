# Timón · guía de instalación y uso

Todo lo que necesitas para instalarlo, entender qué hace y aprovecharlo: requisitos,
instalación paso a paso, cada pantalla explicada, ventajas y problemas frecuentes.

**[1. Requisitos](#1-requisitos)** · **[2. Instalar](#2-instalar)** ·
**[3. Abrir](#3-abrir)** · **[4. Atajos](#4-atajos)** ·
**[5. Las pantallas](#5-las-pantallas)** · **[6. Ventajas](#6-ventajas)** ·
**[7. Problemas frecuentes](#7-problemas-frecuentes)** ·
**[8. Actualizar y desinstalar](#8-actualizar-y-desinstalar)**

---

## 1. Requisitos

| Qué | Detalle |
| --- | --- |
| Sistema | Linux con escritorio (GNOME, KDE, XFCE…). Probado en Ubuntu sobre Wayland y X11 |
| Python | 3.10 o superior (viene con la distribución) |
| GTK + VTE | `python3-gi` y `gir1.2-vte-2.91` |
| Opcional: IA local | [Ollama](https://ollama.com) en `127.0.0.1:11434` |
| Opcional: OpenCode | Su servidor local en `127.0.0.1:49374` |
| Opcional: equipos | `openssh-client` en tu equipo y `tmux` en el remoto para las sesiones |
| Opcional: iPhone | Safari en el iPhone y la misma red wifi (o Tailscale) |
| Opcional: dictado | `pw-record` (PipeWire) o `arecord` (ALSA) y `whisper-ctranslate2` |

Solo las tres primeras filas son obligatorias. Sin Ollama, sin OpenCode y sin
Whisper la aplicación abre igual: la terminal y las tareas funcionan siempre.

---

## 2. Instalar

### 2.1 Dependencias del sistema

```bash
sudo apt install python3-gi gir1.2-vte-2.91
```

### 2.2 Descargar y ejecutar el instalador

```bash
git clone https://github.com/SaveFail/timon.git
cd timon
./instalar.sh
```

`instalar.sh` comprueba GTK y VTE, copia las tipografías del proyecto a
`~/.local/share/fonts/Timon`, deja el comando `timon` en `~/.local/bin`, y crea
dos lanzadores en el menú de aplicaciones: **Timón** y **Timón terminal**.

Si `~/.local/bin` no está en el `PATH`, el propio script te avisa; añádelo con:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && source ~/.bashrc
```

### 2.3 (Opcional) IA local sin censura

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull huihui_ai/deepseek-r1-abliterated:14b
```

Timón elige ese modelo por defecto si está entre los instalados.

### 2.4 (Opcional) Dictado por voz

```bash
uv tool install whisper-ctranslate2     # o: pipx install whisper-ctranslate2
```

En Ubuntu 24.04 el grabador `pw-record` ya viene con PipeWire; en otras
distribuciones instala el paquete de `alsa-utils` para tener `arecord`.

### 2.5 Primer arranque

```bash
timon
```

La primera vez que abras el panel **IA local** el modelo tarda en cargar en
memoria; en CPU puede responder en 20–90 segundos por respuesta. No es un
bloqueo: es el tiempo del modelo local.

---

## 3. Abrir

| Forma | Qué abre |
| --- | --- |
| `timon` | La ventana normal con barra lateral, cabecera y pestañas |
| `timon terminal` | Directo a la terminal a pantalla completa |
| `timon equipos` | La vista de equipos por SSH |
| `timon web iphone` | Sirve Timón en la red local, con clave y QR, para el iPhone |
| `timon personalizar` | La ventana con el panel de apariencia abierto |
| `timon estado` | Dependencias, servicios y memoria usada (en la terminal) |
| `timon parar` | Cierra la aplicación y el servidor web si estuviera activo |

Desde el menú de aplicaciones: **Timón** y **Timón terminal**.

---

## 4. Atajos

| Tecla | Acción |
| --- | --- |
| `Ctrl` + `Shift` + `T` | Nueva terminal |
| `Ctrl` + `Shift` + `W` | Cerrar la terminal actual |
| `Ctrl` + `Shift` + `D` | Dos terminales juntas (horizontal o vertical) |
| `Ctrl` + `Shift` + `F` o `F11` | Pantalla completa (se sale con el botón flotante o la misma tecla) |
| `Ctrl` + `B` | Mostrar u ocultar la barra lateral |
| `Ctrl` + `Tab` / `Alt` + `1…5` | Cambiar de pantalla: Terminal, Tareas, IA local, OpenCode, Equipos |
| `Ctrl` + `PageUp` / `PageDown` | Cambiar de pestaña de terminal |
| `Enter` en la barra de chat | Enviar la instrucción a la terminal activa |

---

## 5. Las pantallas

### 5.1 Terminal

Terminal de verdad (VTE, el mismo motor de las terminales de GNOME): `vim`,
`htop`, `ssh`, colores y aplicaciones de pantalla completa funcionan igual que
en una consola del sistema.

<img src="capturas/01-terminal.png" alt="Terminal con pestañas y barra de chat" width="900">

- **Pestañas** arriba; la × de cada una la cierra.
- **Dos terminales juntas** con `Ctrl+Shift+D`: se reparten la ventana y en
  pantalla completa se ven las dos.
- Los procesos abiertos se terminan al cerrar Timón; las tareas sí persisten.

### 5.2 Barra de chat de la terminal

Debajo de las terminales hay una barra para escribir o dictar instrucciones y
enviarlas a la terminal activa:

<img src="capturas/02-barra-de-chat.png" alt="Barra de chat con destino, micrófono y botón Enviar" width="1000">

- La etiqueta de la izquierda dice **a cuál va**: `→ Terminal 1`, `→ Shell`,
  `→ Tareas · git`…
- Escribe y pulsa **Enter** (o **Enviar**): el texto se teclea en esa terminal y
  se ejecuta, exactamente como si lo escribieras a mano. Sirve para el shell,
  para `opencode` o para cualquier TUI.
- El **micrófono** dicta con Whisper en local y deja el texto en la barra para
  que lo revises antes de enviarlo. Al dictar no se tocan mayúsculas ni nombres:
  un comando sigue siendo un comando.
- El foco se queda en la barra, así que puedes mandar varias instrucciones
  seguidas sin volver a hacer clic. Con dos terminales juntas, recibe la que
  tenga el foco.

### 5.3 Pantalla completa

`Ctrl+Shift+F` deja solo la terminal y la barra de chat: sin barra lateral, sin
cabecera y sin pestañas. Se sale con el botón **Salir** de la esquina o con la
misma combinación.

<img src="capturas/09-pantalla-completa.png" alt="Pantalla completa con la barra de chat" width="900">

### 5.4 Barra lateral y tareas terminadas

La barra lateral es el menú de la aplicación. Debajo de **OpenCode** aparece la
sección **TERMINADAS**: las últimas tareas cerradas, con ✓ y cuánto hace que se
cerraron.

<img src="capturas/07-barra-lateral.png" alt="Barra lateral con la sección TERMINADAS" width="260">

- Cada fila abre la pantalla de **Tareas**.
- **Ver tareas** hace lo mismo; el ↻ vuelve a leer `data/tareas.json` por si otra
  ventana o la versión web lo cambiaron.
- Se actualiza sola al marcar o cerrar una tarea.
- Abajo del todo están los indicadores de **Ollama** y **OpenCode**: verde si
  responden.

### 5.5 Tareas por procesos

Cada tarea es un proceso con pasos, proyecto y nota.

<img src="capturas/03-tareas.png" alt="Tareas con pasos, progreso y botón Continuar" width="900">

- Escribe arriba y pulsa **Enter** (o **Añadir**) para crear una tarea.
- El círculo de la izquierda la marca como hecha: se tacha y pasa a cerradas.
- **Ver hechas** muestra también las cerradas.
- El lápiz abre los detalles: título, proyecto, nota, pasos y **Continuar en**.
- **Continuar** completa el paso actual, marca el proceso en curso y abre el
  chat elegido con el siguiente paso: **IA local** (recomendar), **OpenCode**
  (ejecutar cambios) o **Terminal** (copiar el prompt).
- Los pasos se marcan desde la propia tarjeta y el progreso se actualiza solo.
- Todo se guarda en `data/tareas.json`, en texto plano.

### 5.6 Aviso de preguntas de la IA

Cuando la IA termina con una pregunta, aparece este aviso abajo a la izquierda:

<img src="capturas/04-aviso-preguntas.png" alt="Aviso con una pregunta de la IA, opciones y respuesta escrita" width="900">

- **Opciones** (Sí / No / Mañana…): al pulsar, la respuesta se envía al chat.
- **Otra respuesta**: escribe o dicta en la barra del aviso y pulsa **Enter**.
- **Abrir**: da la pregunta por atendida —el aviso desaparece y no vuelve— y
  lleva al chat con la pregunta preparada.
- El aviso se **arrastra** desde el asa ⋮⋮ (la posición se guarda), se quita con
  la **X** y se recupera con la campana de la cabecera.
- El **reloj** programa un recordatorio de 1 a 180 minutos.
- Se alimenta de `data/decisiones.json`, así que otras herramientas pueden
  dejarle preguntas.

### 5.7 IA local

Chat con los modelos de Ollama en streaming, sin enviar nada fuera del equipo.

<img src="capturas/05-ia-local.png" alt="Chat con la IA local" width="900">

- El selector se llena con los modelos instalados y prefiere
  `huihui_ai/deepseek-r1-abliterated:14b` si está.
- **Modo tareas**: la IA puede proponer un comando o un archivo; Timón lo muestra
  en una tarjeta y **nada se ejecuta sin que pulses Ejecutar**. El resultado
  vuelve al modelo para el siguiente paso.
- Las respuestas con viñetas ofrecen **Añadir N tareas** a tu lista.
- La barra de abajo también tiene micrófono y envía con **Enter**.

### 5.8 Sesiones de OpenCode

<img src="capturas/06-sesiones-opencode.png" alt="Sesiones de OpenCode con estado y progreso" width="900">

- Lista las sesiones del servidor local con su estado (**EN CURSO** /
  **TERMINADA**), la carpeta, el modelo y el progreso de sus tareas.
- **Abrir** crea una pestaña con `opencode --session` en la carpeta de la sesión.
- **Nueva sesión** abre `opencode` en tu carpeta personal.
- Con el cursor en una pestaña de OpenCode, la barra de chat de la terminal sirve
  para escribirle instrucciones sin tocar el teclado de la TUI.

### 5.9 Equipos por SSH

<img src="capturas/10-equipos.png" alt="Equipos por SSH con sesiones tmux y terminal remota" width="900">

La vista **Equipos** (menú lateral, `timon equipos` o `Alt` + `5`) reúne tus
máquinas en la misma ventana:

- **Añadir equipo** pide nombre, host o IP, usuario, puerto y la clave privada
  (opcional). **Importar `~/.ssh/config`** trae los `Host` que ya usas, con su
  `HostName`, `User`, `Port` e `IdentityFile`.
- **Probar conexión** lanza `ssh ... true` en segundo plano con `BatchMode` para
  no quedarse pidiendo contraseña. Usa tu agente SSH.
- **Terminal** abre una pestaña VTE con `ssh` interactivo; allí sí puedes
  escribir la contraseña o la frase de la clave.
- **Sesiones tmux** consulta `tmux list-sessions` y muestra nombre, ventanas y si
  la sesión está en uso. **Enganchar** entra con
  `tmux new-session -A -s <nombre>`: retoma la sesión sin cerrarla.
- **Abrir tmux** crea o retoma la sesión con el nombre que escribas. Así un CLI
  remoto (por ejemplo `opencode` o una compilación) sigue vivo aunque cierres
  Timón; al volver a entrar, la sesión está donde la dejaste.
- En la **barra lateral** aparece **EQUIPOS** con las primeras cuatro máquinas;
  un clic abre su terminal. El **+** añade una nueva.

Los equipos se guardan en `data/maquinas.json`:

```json
[{"id": "mq1a2b3c", "nombre": "Servidor", "host": "203.0.113.10",
  "usuario": "root", "puerto": 22, "clave": "~/.ssh/id_ed25519"}]
```

No se guardan contraseñas ni frases de clave: la autenticación la resuelven
`ssh`, tu agente y `~/.ssh`. Para que funcionen las sesiones, el equipo remoto
necesita `tmux` (`sudo apt install tmux`). Si el remoto no tiene la clave del
equipo en `known_hosts`, la primera conexión pedirá confirmarla en la pestaña de
la terminal.

### 5.10 Personalizar

<img src="capturas/08-personalizar.png" alt="Panel de apariencia" width="620">

- Temas de un clic: **Timón**, **Noche**, **Papel**, **Contraste**.
- Colores de fondo, tarjetas, texto, acento, botones y terminal.
- Letra y tamaño de la interfaz y de la terminal; paleta de sintaxis.
- Densidad, ancho y lado de la barra lateral, e imagen de fondo para la barra.
- Distribución: pestañas o dos terminales juntas.
- Todo con vista previa y guardado automático en `data/config.json`.
  **Restablecer** vuelve al tema original.

### 5.11 Dictado

El micrófono de la cabecera, el de la barra de la terminal, el del aviso y el
del chat de IA graban, transcriben con Whisper en local y colocan el texto donde
estabas escribiendo. Si no hay ningún campo activo, se copia al portapapeles.
Modelo por defecto: `small`; se cambia con `TIMON_WHISPER_MODELO=medium timon`.

### 5.12 Timón en el iPhone

<img src="capturas/11-iphone.png" alt="Timón en el iPhone con tareas, terminales y equipos" width="320">

La app nativa no corre en iOS. Para el iPhone, Timón se sirve como **PWA** desde
tu equipo:

```bash
timon web iphone
```

- Comprueba si ya hay un servidor web de Timón y lo reinicia escuchando en la red
  local, con una **clave aleatoria** guardada en `data/web.json`.
- Enseña la dirección `http://<tu-ip>:8096/?clave=…` y abre una página con un
  **QR**. Escanéalo con la cámara del iPhone.
- En Safari, **Compartir → Añadir a pantalla de inicio**: queda como app, a
  pantalla completa y con su icono.

La primera vez se guarda la clave en una cookie; si el iPhone pierde la sesión,
la página de acceso la pide. El servidor rechaza las llamadas a la API sin ella:
no es una web abierta.

En el iPhone tienes las mismas pantallas adaptadas a la pantalla táctil:

- **Tareas** con pasos y progreso.
- **Terminales** con una barra de teclas (`Esc`, `Tab`, flechas, `Ctrl+C`,
  `Ctrl+D`, `Ctrl+Z`, `Ctrl+L`, `|`, `/`…) y un campo para escribir comandos.
- **Equipos** por SSH: abrir terminal, listar y enganchar sesiones tmux, editar.
- **OpenCode** e **IA local** (la IA corre en el ordenador).
- El aviso **Añadir a pantalla de inicio** aparece una vez y se puede cerrar.

La dirección del QR lleva la clave: no la compartas ni la publiques. Fuera de la
red de casa, usa una VPN (Tailscale en el iPhone y en el ordenador) o un túnel
HTTPS; no expongas el puerto directamente a Internet.


---

## 6. Ventajas

- **Una sola ventana para trabajar.** Terminal, tareas con progreso, IA local,
  tus sesiones de OpenCode y los equipos remotos por SSH en el mismo sitio, sin
  cambiar de aplicación ni de pestaña del navegador.
- **También en el iPhone.** `timon web iphone` la sirve como app (PWA) en la red
  local, con clave y QR, sin publicar nada en la App Store.
- **Ligero de verdad.** Unos 100 MB de RAM en marcha. No hay Electron, ni
  navegador embebido, ni servidor web de por medio.
- **Terminal real.** VTE, el mismo motor que usa GNOME Terminal: `vim`, `htop`,
  `ssh`, `tmux` y TUI a color funcionan sin sorpresas.
- **Nada sale del equipo.** La IA corre en Ollama, el dictado en Whisper local y
  las tareas en un JSON tuyo. No hay cuenta, ni nube, ni telemetría.
- **Hablas o escribes, pero no peleas con la TUI.** La barra de chat teclea por
  ti en la terminal activa, con dictado, y mantiene el foco para seguir.
- **Las tareas no se pierden.** Persisten en `data/tareas.json` y se pueden leer
  o editar con cualquier editor de texto.
- **La IA propone, tú decides.** El modo tareas muestra cada comando o archivo
  en una tarjeta con Ejecutar/Cancelar: nada se ejecuta solo.
- **Se adapta a tu gusto y a tu pantalla.** Cuatro temas, tipografías, densidad,
  barra lateral a un lado u otro, con o sin imagen, y dos terminales juntas.
- **Todo local y auditable.** Es Python y GTK, sin dependencias raras: puedes
  leerlo entero antes de ejecutarlo.

---

## 7. Problemas frecuentes

| Síntoma | Causa probable | Solución |
| --- | --- | --- |
| «faltan python3-gi / VTE» | Faltan dependencias | `sudo apt install python3-gi gir1.2-vte-2.91` |
| `timon: orden no encontrada` | `~/.local/bin` fuera del PATH | Añadirlo a `.bashrc` y reabrir la terminal |
| «Ollama parado» | El servicio no corre | `ollama serve` o `docker start ollama` |
| «OpenCode sin respuesta» | Servidor apagado o clave distinta | Revisa el servidor en `127.0.0.1:49374` y `~/.config/opencode/service.json` |
| El micrófono no graba | Falta grabador o permiso | Instala `alsa-utils` o revisa `pw-record`; comprueba el permiso de micrófono del escritorio |
| «No pude transcribir» | Whisper no está instalado | `uv tool install whisper-ctranslate2` |
| Un equipo SSH no conecta | Clave, puerto o `known_hosts` | Abre su **Terminal** y lee el error de `ssh`; revisa `~/.ssh/config` |
| «Sin sesiones tmux abiertas» | El remoto no tiene tmux o no hay sesiones | Instala `tmux` en el equipo o crea una con **Abrir tmux** |
| El iPhone no abre Timón | No está en la misma red o el puerto está filtrado | Comprueba la IP del QR y que el firewall permita el 8096; fuera de casa, usa Tailscale |
| El iPhone pide clave otra vez | Se borró la cookie del sitio | Vuelve a abrir el enlace con `?clave=…` o escribe la clave de `data/web.json` |
| No aparece la barra de chat | Ventana vieja abierta | Cierra Timón y vuelve a abrirlo |
| Quiero empezar de cero en tareas | Datos de prueba | Cierra la app y borra `data/tareas.json` |
| La IA tarda mucho | Modelo de 14B en CPU | Usa uno más pequeño en el selector o espera: es local |

---

## 8. Actualizar y desinstalar

### Actualizar

```bash
cd ~/timon
git pull
./instalar.sh        # solo si cambian tipografías, iconos o lanzadores
```

Los datos (`data/tareas.json`, `data/config.json`, `data/decisiones.json`) no se
tocan al actualizar.

### Desinstalar

```bash
rm ~/.local/bin/timon
rm ~/.local/share/applications/timon.desktop \
   ~/.local/share/applications/timon-terminal.desktop
rm -rf ~/.local/share/fonts/Timon
```

Después puedes borrar la carpeta `~/timon`. Si quieres conservar tus tareas,
guarda antes `data/tareas.json`.

---

MIT · [README](README.md) · [Guía rápida](LEEME.md)
