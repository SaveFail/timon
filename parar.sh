#!/usr/bin/env bash
# Detiene el servidor de Timón (y con él, sus terminales).
if pkill -f "/timon/servidor.py"; then
  echo "Timón detenido."
else
  echo "Timón no estaba corriendo."
fi
