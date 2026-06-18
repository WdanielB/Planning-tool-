"""Catálogo de procesos."""
from fastapi import APIRouter

from ..db import get_connection

router = APIRouter(prefix="/api/procesos", tags=["procesos"])


@router.get("")
def listar_procesos():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, nombre, orden, es_rastreado FROM proceso ORDER BY orden"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
