#!/usr/bin/env bash
# Instala Timón como aplicación nativa de escritorio y comando de terminal.
set -euo pipefail
cd "$(dirname "$0")"
RAIZ="$(pwd)"

if ! python3 - <<'PY' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Vte
PY
then
  echo "Faltan las dependencias nativas. Instálalas con:" >&2
  echo "  sudo apt install python3-gi gir1.2-vte-2.91" >&2
  exit 1
fi

# Tipografías del proyecto (solo para el usuario)
mkdir -p "$HOME/.local/share/fonts/Timon"
cp -f public/fuentes/Poppins-Regular.ttf public/fuentes/Poppins-Medium.ttf \
      public/fuentes/Poppins-SemiBold.ttf public/fuentes/Poppins-Bold.ttf \
      public/fuentes/StoryMasterDisplay-Bold.ttf \
      public/fuentes/JetBrainsMono-Regular.ttf public/fuentes/JetBrainsMono-Bold.ttf \
      "$HOME/.local/share/fonts/Timon/" 2>/dev/null || true
fc-cache -f >/dev/null 2>&1 || true

# Comando `timon`
mkdir -p "$HOME/.local/bin"
ln -sf "$RAIZ/timon" "$HOME/.local/bin/timon"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) echo "Aviso: añade ~/.local/bin al PATH para escribir «timon»." ;;
esac

# Lanzadores del menú
mkdir -p "$HOME/.local/share/applications" "$HOME/.local/share/icons"
cp -f "$RAIZ/public/icono-512.png" "$HOME/.local/share/icons/timon.png"
cat > "$HOME/.local/share/applications/timon.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Timón
Comment=Terminal, tareas, OpenCode e IA local
Exec=$RAIZ/timon
Icon=$HOME/.local/share/icons/timon.png
Terminal=false
Categories=Development;
StartupNotify=true
DESKTOP
cat > "$HOME/.local/share/applications/timon-terminal.desktop" <<DESKTOP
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
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

# Si quedó el servicio web de versiones anteriores, se apaga y se retira.
if systemctl --user cat timon.service >/dev/null 2>&1; then
  systemctl --user disable --now timon.service >/dev/null 2>&1 || true
  rm -f "$HOME/.config/systemd/user/timon.service"
  systemctl --user daemon-reload >/dev/null 2>&1 || true
  echo "Servicio web anterior detenido y retirado."
fi

echo
echo "Timón instalado."
echo "  timon            abre la aplicación de escritorio"
echo "  timon terminal   abre en terminal a pantalla completa"
echo "  timon web        versión web opcional (navegador)"
