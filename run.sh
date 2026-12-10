#!/usr/bin/env bash
# Arranca Timón nativo en primer plano.
RAIZ="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$RAIZ/timon-gtk.py" "$@"
