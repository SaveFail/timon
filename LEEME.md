# Timón · guía rápida

Guía completa (instalación, pantallas, ventajas y problemas frecuentes):
**[INSTALACION.md](INSTALACION.md)**.

## 1. Instalar

```bash
cd ~/timon
./instalar.sh
```

Comprueba GTK3 + VTE, copia las tipografías, deja el comando `timon` y crea los
lanzadores **Timón** y **Timón terminal**. Si falta algo:

```bash
sudo apt install python3-gi gir1.2-vte-2.91
```

## 2. Abrir

```bash
timon            # ventana normal
timon terminal   # terminal a pantalla completa
timon equipos    # vista de equipos por SSH
timon web iphone # Timón para el iPhone con clave y QR
```

Con el lanzador del menú se abre igual. La app no usa navegador.

## 3. Terminal

- `Ctrl+Shift+T` abre otra pestaña. La × de la pestaña la cierra.
- `Ctrl+PageUp/PageDown` o `Alt+←/→` cambian de pestaña.
- **Dos terminales juntas**: `Ctrl+Shift+D` o el botón de la cabecera. Se
  dividen en horizontal o vertical; en pantalla completa se ven las dos.
- **Barra lateral**: `Ctrl+B` o el botón de menú para ocultarla y recuperarla.
- **Pantalla completa**: `Ctrl+Shift+F` o `F11`. Desaparecen rail, cabecera,
  pestañas y título. Se sale con el botón flotante «Salir» o el mismo atajo.
- **Barra de chat** (abajo): escribe o dicta y pulsa **Enter**; el texto se
  teclea en la terminal activa y se ejecuta, igual que si lo escribieras. La
  etiqueta de la izquierda dice a cuál va (**→ Terminal 1**, **→ Shell**…). Con
  dos terminales juntas, recibe la que tenga el foco. También está en pantalla
  completa.
- Los procesos que dejes abiertos se terminan al cerrar la app.

## 4. Personalizar

La paleta de la cabecera (o `timon personalizar`) abre el panel de apariencia:

- Temas de un clic: Timón, Noche, Papel y Contraste.
- Colores de fondo, tarjetas, texto, acento y terminal.
- Letra y tamaño de la interfaz y de la terminal.
- Paleta de sintaxis del terminal.
- Densidad, ancho y lado de la barra lateral, y si se muestra.
- Pestañas o dos terminales juntas (horizontal/vertical).
- Imagen para la barra lateral.
- Vista previa en el panel y en la ventana.

Los cambios se aplican al momento y se guardan en `data/config.json`.

## 5. Tareas

- Escribe y pulsa Enter, o el botón **Añadir**.
- El círculo de la izquierda la marca como hecha; se tacha y pasa a «cerradas».
- **Ver hechas** muestra también las tareas terminadas.
- El lápiz abre los detalles: título, proyecto, nota, pasos y **Continuar en**
  (IA, OpenCode o Terminal).
- **Continuar** completa el paso actual, marca el proceso en curso y abre el chat
  elegido con el siguiente paso y una petición de recomendaciones.
- Los pasos se marcan desde la propia tarjeta; el progreso se actualiza solo.
- Todo se guarda en `data/tareas.json`.

Abajo, **en la barra lateral y debajo de OpenCode**, está la lista **TERMINADAS**:
las tareas ya cerradas (las 4 últimas) con ✓ y cuánto hace que se cerraron. Cada
fila abre la pantalla de Tareas; **Ver tareas** hace lo mismo y ↻ vuelve a leer
`data/tareas.json` (por si otra ventana o la versión web las cambia). Se refresca
sola al marcar una tarea. Aparece cuando la ventana tiene al menos 900 px de ancho;
si estrechas o escondes la barra, se oculta.

El **aviso flotante** de abajo a la izquierda ya no lista procesos: solo aparece
cuando la IA termina con una pregunta y para los recordatorios. En el aviso:

- **Opciones**: los botones responden y la respuesta se envía al chat.
- **Otra respuesta**: escribe o dicta en la barra del aviso y pulsa **Enter**.
- **Abrir**: da la pregunta por atendida (el aviso desaparece y no vuelve) y
  lleva al chat con la pregunta preparada.

- **Mover**: arrastra desde el asa ⋮⋮; la posición queda guardada.
- **Quitar**: la X. Para recuperarlo, la campana de la cabecera.
- **Recordatorio**: el reloj del aviso; elige minutos (1–180), el aviso se cierra
  y vuelve a abrirse al cumplirse el tiempo.

## 6. IA local

- La pestaña **IA local** usa Ollama en `127.0.0.1:11434`.
- Si está parado: `docker start ollama` o `ollama serve`.
- El selector se llena con `ollama list` y prefiere
  `huihui_ai/deepseek-r1-abliterated:14b`, la versión sin censura instalada.
- **Modo tareas**: la IA puede proponer un comando o escribir un archivo. Timón
  lo muestra en una tarjeta; pulsa **Ejecutar** para hacerlo (o Cancelar). El
  resultado vuelve al modelo para el siguiente paso. Nada se ejecuta solo.
- Las respuestas con viñetas muestran **Añadir N tareas**.

## 7. OpenCode

- La pestaña **OpenCode** lee las sesiones de `127.0.0.1:49374` con la clave de
  `~/.config/opencode/service.json`.
- **Abrir** crea una pestaña con `opencode --session` en la carpeta de la sesión.
- El modelo local aparece como `ollama/huihui_ai/deepseek-r1-abliterated:14b`;
  **Continuar → OpenCode** de un proceso lo usa.
- La vista lista las **sesiones de OpenCode** con su estado (**EN CURSO** /
  **TERMINADA**), la carpeta, el modelo y las tareas que tengan; **Abrir** las
  abre en una pestaña.
- La **barra lateral** (debajo de OpenCode) muestra las **tareas terminadas de
  Timón**, no las sesiones: es donde vive tu trabajo, no el del CLI.
- En el CLI de OpenCode la **barra lateral y las pestañas de sesión siguen en
  automático** (`cli.json` → `session.sidebar: auto`, `tabs.mode: auto`). No las
  ocultes: son preferencia del usuario.
- **Nueva sesión** abre `opencode` en tu carpeta personal.

## 8. Equipos por SSH

La vista **Equipos** (menú lateral o `timon equipos`) sirve para trabajar en
otras máquinas sin salir de Timón:

- **Añadir equipo**: nombre, host o IP, usuario, puerto y clave privada opcional.
  **Importar `~/.ssh/config`** trae los `Host` que ya usas.
- **Probar conexión** comprueba la clave en segundo plano.
- **Terminal** abre una pestaña con `ssh` en ese equipo (si pide contraseña, se
  escribe ahí).
- **Sesiones tmux** lista las sesiones remotas con sus ventanas y si están en
  uso; **Enganchar** entra con `tmux new-session -A -s <sesión>`.
- **Abrir tmux** crea (o retoma) una sesión con el nombre que escribas. Sirve
  para dejar un CLI remoto vivo aunque cierres Timón.

No se guardan contraseñas: solo `data/maquinas.json` con host, usuario, puerto y
ruta de clave. La autenticación la resuelven `ssh`, tu agente y `~/.ssh`. En la
barra lateral aparece **EQUIPOS** con las primeras cuatro máquinas; un clic abre
su terminal.

## 9. Dictado

- El micrófono de la cabecera, del campo de tareas o de la IA graba con
  `pw-record`/`arecord`.
- Pulsa otra vez para detener y transcribir con Whisper.
- El texto se corrige (marcas, comas, cifras) y se inserta en el último campo
  que usaste; si no hay campo, se copia al portapapeles.
- Modelo: `small` por defecto. Se cambia con `TIMON_WHISPER_MODELO=medium timon`.

## 10. Timón en el iPhone

La app nativa no corre en iOS. Timón se sirve como web instalable (PWA):

```bash
timon web iphone
```

- Se abre una página con un **QR**; escanéalo con la cámara del iPhone.
- En Safari: **Compartir → Añadir a pantalla de inicio**. Queda como una app.
- La primera vez la clave va en el enlace; después se guarda en una cookie.
- Tienes tareas, terminales con barra de teclas (`Esc`, `Tab`, flechas, `Ctrl+C`…),
  OpenCode, **Equipos por SSH** e IA local (la IA corre en el ordenador).
- `timon web parar` detiene el servidor.
- La clave está en `data/web.json`. El enlace del QR la incluye: no lo compartas.
  Fuera de casa usa Tailscale u otra VPN, no abras el puerto a Internet.

## 11. Versión web opcional

Para compartir una terminal por enlace o dictar con Google:

```bash
timon web
timon web parar
```

No hace falta para la app nativa.

## 12. Si algo falla

| Síntoma | Causa probable |
| --- | --- |
| «faltan python3-gi / VTE» | `sudo apt install python3-gi gir1.2-vte-2.91` |
| «Ollama parado» | Arranca Ollama; el resto sigue funcionando |
| «OpenCode sin respuesta» | Revisa el servidor y `~/.config/opencode/service.json` |
| El micrófono no graba | Revisa `pw-record`/`arecord` y los permisos de audio |
| Un equipo SSH no conecta | Abre su **Terminal** y lee el error; revisa la clave, el puerto y `~/.ssh/config` |
| «Sin sesiones tmux abiertas» | Instala `tmux` en el remoto o crea una con **Abrir tmux** |
| El iPhone no abre Timón | Misma wifi y puerto 8096 permitido; fuera de casa, Tailscale |
| El iPhone vuelve a pedir clave | Vuelve a abrir el enlace con `?clave=…` o usa la de `data/web.json` |
| Quiero empezar de cero en tareas | Cierra la app y borra `data/tareas.json` |

## 13. Desinstalar

```bash
rm ~/.local/bin/timon
rm ~/.local/share/applications/timon.desktop \
   ~/.local/share/applications/timon-terminal.desktop
```
