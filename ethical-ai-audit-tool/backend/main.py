"""Punto de entrada del servidor web: `uvicorn backend.main:app` (o `./iniciar.sh`)."""
from .interfaz.api.app import app

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", port=8000)
