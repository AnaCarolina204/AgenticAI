#!/usr/bin/env bash
# Levanta la interfaz web de la auditoría en http://127.0.0.1:8000
# Uso:  ./iniciar.sh            (usa la interfaz ya compilada)
#       ./iniciar.sh --build    (la recompila antes; requiere Node)
set -e
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/backend${PYTHONPATH:+:$PYTHONPATH}"

if [ "$1" = "--build" ] || [ ! -f frontend/dist/index.html ]; then
  echo "Compilando la interfaz..."
  (cd frontend && npm install --no-audit --no-fund --loglevel=error && npm run build --silent)
fi

if ss -ltn 2>/dev/null | grep -q ":8000 "; then
  echo "El puerto 8000 ya está en uso. Cierra el otro servidor o usa:  PORT=8001 ./iniciar.sh"
  [ -z "$PORT" ] && exit 1
fi

PORT="${PORT:-8000}"
echo
echo "  Abre en el navegador:  http://127.0.0.1:${PORT}"
echo "  Para detener: Ctrl+C"
echo
exec venv/bin/python -m uvicorn auditoria_etica.interfaz.api.app:app --port "$PORT"
