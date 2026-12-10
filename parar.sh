#!/usr/bin/env bash
# Cierra Timón (aplicación nativa y, si estuviera activo, el servidor web).
RAIZ="$(cd "$(dirname "$0")" && pwd)"
exec "$RAIZ/timon" parar
