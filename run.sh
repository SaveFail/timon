#!/usr/bin/env bash
# Arranca Timón en primer plano.  ./run.sh --host 0.0.0.0  para abrirlo en la red local.
RAIZ="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$RAIZ/servidor.py" "$@"
