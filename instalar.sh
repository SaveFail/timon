#!/usr/bin/env bash
# Instala Timón como servicio de usuario de systemd.
set -euo pipefail
cd "$(dirname "$0")"
RAIZ="$(pwd)"
PUERTO="${TIMON_PUERTO:-8096}"
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then echo "Falta python3."; exit 1; fi

mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/timon.service <<EOF
[Unit]
Description=Timon · cabina de trabajo
After=graphical-session.target

[Service]
Type=simple
WorkingDirectory=$RAIZ
ExecStart=$PY $RAIZ/servidor.py
Restart=on-failure
RestartSec=3
Environment=TIMON_PUERTO=$PUERTO

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now timon.service
sleep 1
systemctl --user --no-pager --lines=0 status timon.service || true

# Comando `timon` para abrirlo desde cualquier terminal
mkdir -p ~/.local/bin
ln -sf "$RAIZ/timon" ~/.local/bin/timon
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) echo "Aviso: añade ~/.local/bin al PATH para escribir «timon»." ;;
esac

# Lanzador en el menú de aplicaciones
mkdir -p ~/.local/share/applications ~/.local/share/icons
cp "$RAIZ/public/icono-512.png" ~/.local/share/icons/timon.png
cat > ~/.local/share/applications/timon.desktop <<DESKTOP
[Desktop Entry]
Type=Application
Name=Timón
Comment=Cabina de trabajo: tareas, terminales e IA local
Exec=$RAIZ/timon abrir
Icon=$HOME/.local/share/icons/timon.png
Terminal=false
Categories=Development;
StartupNotify=true
DESKTOP
cat > ~/.local/share/applications/timon-terminal.desktop <<DESKTOP
[Desktop Entry]
Type=Application
Name=Timón terminal
Comment=Terminal a pantalla completa
Exec=$RAIZ/timon terminal
Icon=$HOME/.local/share/icons/timon.png
Terminal=false
Categories=Development;
StartupNotify=true
DESKTOP
update-desktop-database ~/.local/share/applications 2>/dev/null || true

echo
echo "Timón está en http://127.0.0.1:$PUERTO"
echo "Abre la ventana con:  timon"
echo "Solo la terminal:     timon terminal"
echo "Logs:                 journalctl --user -u timon -f"
