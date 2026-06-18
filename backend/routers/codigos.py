"""Catálogo de códigos de baranda: tabla editable + importación CSV/Excel.

El tiempo (tiempo_unitario_min / tiempo_total_min) lo calcula la propia base
mediante columnas generadas, así que aquí solo se guardan codigo/longitud/cantidad.
El total_mm se recalcula como longitud × cantidad.
"""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..codigos_import import parse_codigos_file
from ..db import get_connection
from ..models import CodigosGuardar

router = APIRouter(prefix="/api/codigos", tags=["codigos"])

_COLS = (
    "id, codigo, longitud_mm, cantidad, total_mm, "
    "tiempo_unitario_min, tiempo_total_min"
)


def _listar(conn) -> list[dict]:
    rows = conn.execute(
        f"SELECT {_COLS} FROM codigos ORDER BY longitud_mm DESC, codigo"
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("")
def listar_codigos():
    conn = get_connection()
    try:
        return _listar(conn)
    finally:
        conn.close()


@router.post("/guardar")
def guardar_codigos(data: CodigosGuardar):
    conn = get_connection()
    try:
        for cid in data.eliminar:
            conn.execute("DELETE FROM codigos WHERE id = ?", (cid,))

        for r in data.rows:
            codigo = (r.codigo or "").strip()
            if not codigo:
                continue  # fila vacía: se ignora
            if r.longitud_mm is None or r.longitud_mm <= 0:
                raise HTTPException(400, f"'{codigo}': la longitud debe ser mayor que 0.")
            cantidad = r.cantidad if r.cantidad and r.cantidad > 0 else 1
            total = r.longitud_mm * cantidad
            if r.id:
                conn.execute(
                    """UPDATE codigos
                       SET codigo = ?, longitud_mm = ?, cantidad = ?, total_mm = ?
                       WHERE id = ?""",
                    (codigo, r.longitud_mm, cantidad, total, r.id),
                )
            else:
                conn.execute(
                    """INSERT INTO codigos (codigo, longitud_mm, cantidad, total_mm)
                       VALUES (?, ?, ?, ?)""",
                    (codigo, r.longitud_mm, cantidad, total),
                )
        conn.commit()
        return _listar(conn)
    finally:
        conn.close()


@router.post("/importar")
async def importar_codigos(
    archivo: UploadFile = File(...),
    reemplazar: bool = Form(False),
):
    contenido = await archivo.read()
    try:
        filas = parse_codigos_file(archivo.filename or "", contenido)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"No se pudo leer el archivo: {e}")

    if not filas:
        raise HTTPException(400, "No se encontraron códigos válidos en el archivo.")

    conn = get_connection()
    try:
        if reemplazar:
            conn.execute("DELETE FROM codigos")
        for f in filas:
            total = f["longitud_mm"] * f["cantidad"]
            conn.execute(
                """INSERT INTO codigos (codigo, longitud_mm, cantidad, total_mm)
                   VALUES (?, ?, ?, ?)""",
                (f["codigo"], f["longitud_mm"], f["cantidad"], total),
            )
        conn.commit()
        return {"importados": len(filas), "codigos": _listar(conn)}
    finally:
        conn.close()
