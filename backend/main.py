"""App FastAPI: monta la API y sirve el frontend estático."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .db import init_db
from .routers import codigos, cortes, metricas, modelos, ordenes, procesos

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="Planning Barandas")

app.include_router(procesos.router)
app.include_router(modelos.router)
app.include_router(ordenes.router)
app.include_router(metricas.router)
app.include_router(cortes.router)
app.include_router(codigos.router)


@app.on_event("startup")
def _startup() -> None:
    init_db()


# El frontend se sirve en la raíz "/"
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
