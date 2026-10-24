"""Ubicación de las carpetas del proyecto, en un solo lugar: el resto del código no calcula rutas a mano."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # backend/nucleo/rutas.py -> raíz del proyecto
BACKEND = RAIZ / "backend"
FRONTEND_DIST = RAIZ / "frontend" / "dist"
DATOS = RAIZ / "datos"
CONJUNTOS = DATOS / "conjuntos"  # datasets y sus declaraciones
BASE_CONOCIMIENTO = DATOS / "normas"  # normas y textos que indexa la Capa 1
INDICE_VECTORIAL = DATOS / "indice_vectorial"  # índice de la Capa 1 (generado; no borrar: cuesta días de cuota)
AUDITORIAS = DATOS / "auditorias_guardadas"  # conversaciones y auditorías guardadas (generado)
EVALUACION = RAIZ / "evaluacion"
