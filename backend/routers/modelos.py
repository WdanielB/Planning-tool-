"""CRUD de modelos (códigos de baranda) y sus minutos estimados por proceso."""
from fastapi import APIRouter, HTTPException

from ..db import get_connection
from ..models import ModeloIn

router = APIRouter(prefix="/api/modelos", tags=["modelos"])


def _modelo_dict(conn, modelo_id: int) -> dict:
    m = conn.execute(
        "SELECT id, codigo, nombre, descripcion, creado_en FROM modelo WHERE id = ?",
        (modelo_id,),
    ).fetchone()
    if m is None:
        raise HTTPException(404, "Modelo no encontrado")
    estimados = conn.execute(
        """SELECT p.id AS proceso_id, p.nombre AS proceso, p.orden,
                  COALESCE(mp.minutos_estimados, 0) AS minutos_estimados
           FROM proceso p
           LEFT JOIN modelo_proceso mp
                  ON mp.proceso_id = p.id AND mp.modelo_id = ?
           ORDER BY p.orden""",
        (modelo_id,),
    ).fetchall()
    d = dict(m)
    d["estimados"] = [dict(r) for r in estimados]
    d["total_estimado"] = sum(r["minutos_estimados"] for r in estimados)
    return d


@router.get("")
def listar_modelos():
    conn = get_connection()
    try:
        ids = conn.execute("SELECT id FROM modelo ORDER BY codigo").fetchall()
        return [_modelo_dict(conn, r["id"]) for r in ids]
    finally:
        conn.close()


@router.get("/{modelo_id}")
def obtener_modelo(modelo_id: int):
    conn = get_connection()
    try:
        return _modelo_dict(conn, modelo_id)
    finally:
        conn.close()


def _guardar_estimados(conn, modelo_id: int, estimados):
    for e in estimados:
        conn.execute(
            """INSERT INTO modelo_proceso (modelo_id, proceso_id, minutos_estimados)
               VALUES (?, ?, ?)
               ON CONFLICT(modelo_id, proceso_id)
               DO UPDATE SET minutos_estimados = excluded.minutos_estimados""",
            (modelo_id, e.proceso_id, e.minutos_estimados),
        )


@router.post("")
def crear_modelo(data: ModeloIn):
    conn = get_connection()
    try:
        existe = conn.execute(
            "SELECT 1 FROM modelo WHERE codigo = ?", (data.codigo,)
        ).fetchone()
        if existe:
            raise HTTPException(400, f"Ya existe el código '{data.codigo}'")
        cur = conn.execute(
            "INSERT INTO modelo (codigo, nombre, descripcion) VALUES (?, ?, ?)",
            (data.codigo, data.nombre, data.descripcion),
        )
        modelo_id = cur.lastrowid
        _guardar_estimados(conn, modelo_id, data.estimados)
        conn.commit()
        return _modelo_dict(conn, modelo_id)
    finally:
        conn.close()


@router.put("/{modelo_id}")
def actualizar_modelo(modelo_id: int, data: ModeloIn):
    conn = get_connection()
    try:
        existe = conn.execute("SELECT 1 FROM modelo WHERE id = ?", (modelo_id,)).fetchone()
        if not existe:
            raise HTTPException(404, "Modelo no encontrado")
        choque = conn.execute(
            "SELECT 1 FROM modelo WHERE codigo = ? AND id <> ?", (data.codigo, modelo_id)
        ).fetchone()
        if choque:
            raise HTTPException(400, f"Ya existe el código '{data.codigo}'")
        conn.execute(
            "UPDATE modelo SET codigo = ?, nombre = ?, descripcion = ? WHERE id = ?",
            (data.codigo, data.nombre, data.descripcion, modelo_id),
        )
        _guardar_estimados(conn, modelo_id, data.estimados)
        conn.commit()
        return _modelo_dict(conn, modelo_id)
    finally:
        conn.close()


@router.delete("/{modelo_id}")
def eliminar_modelo(modelo_id: int):
    conn = get_connection()
    try:
        en_uso = conn.execute(
            "SELECT COUNT(*) AS n FROM orden WHERE modelo_id = ?", (modelo_id,)
        ).fetchone()["n"]
        if en_uso:
            raise HTTPException(
                400, "No se puede eliminar: hay órdenes que usan este modelo."
            )
        conn.execute("DELETE FROM modelo WHERE id = ?", (modelo_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
