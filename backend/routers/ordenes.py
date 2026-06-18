"""CRUD de órdenes, avance de procesos y cronómetro."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from ..db import get_connection
from ..models import MinutosManual, OrdenIn, OrdenUpdate

router = APIRouter(prefix="/api/ordenes", tags=["ordenes"])


def _ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def _minutos_corriendo(op) -> float:
    """Minutos acumulados incluyendo el tramo en curso del cronómetro (si corre)."""
    base = op["minutos_reales"]
    if op["cron_inicio"]:
        delta = datetime.now(timezone.utc) - _parse(op["cron_inicio"])
        base += delta.total_seconds() / 60.0
    return round(base, 2)


def _orden_dict(conn, orden_id: int) -> dict:
    o = conn.execute(
        """SELECT o.*, m.codigo AS modelo_codigo, m.nombre AS modelo_nombre
           FROM orden o JOIN modelo m ON m.id = o.modelo_id
           WHERE o.id = ?""",
        (orden_id,),
    ).fetchone()
    if o is None:
        raise HTTPException(404, "Orden no encontrada")
    procesos = conn.execute(
        """SELECT op.*, p.nombre AS proceso, p.orden AS proceso_orden, p.es_rastreado
           FROM orden_proceso op JOIN proceso p ON p.id = op.proceso_id
           WHERE op.orden_id = ? ORDER BY p.orden""",
        (orden_id,),
    ).fetchall()
    d = dict(o)
    procs = []
    for r in procesos:
        pr = dict(r)
        pr["minutos_reales_vivo"] = _minutos_corriendo(r)
        pr["corriendo"] = bool(r["cron_inicio"])
        procs.append(pr)
    d["procesos"] = procs
    d["total_estimado"] = sum(p["minutos_estimados"] for p in procs)
    d["total_real"] = round(sum(p["minutos_reales_vivo"] for p in procs), 2)
    # retraso = real - estimado de procesos TERMINADOS
    term = [p for p in procs if p["estado"] == "terminado"]
    d["retraso"] = round(
        sum(p["minutos_reales_vivo"] for p in term)
        - sum(p["minutos_estimados"] for p in term),
        2,
    )
    d["procesos_terminados"] = len(term)
    d["procesos_total"] = len(procs)
    return d


def _get_op(conn, orden_id: int, proceso_id: int):
    op = conn.execute(
        "SELECT * FROM orden_proceso WHERE orden_id = ? AND proceso_id = ?",
        (orden_id, proceso_id),
    ).fetchone()
    if op is None:
        raise HTTPException(404, "Proceso de la orden no encontrado")
    return op


@router.get("")
def listar_ordenes():
    conn = get_connection()
    try:
        ids = conn.execute("SELECT id FROM orden ORDER BY creado_en DESC").fetchall()
        return [_orden_dict(conn, r["id"]) for r in ids]
    finally:
        conn.close()


@router.get("/{orden_id}")
def obtener_orden(orden_id: int):
    conn = get_connection()
    try:
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


@router.post("")
def crear_orden(data: OrdenIn):
    conn = get_connection()
    try:
        modelo = conn.execute(
            "SELECT id, codigo FROM modelo WHERE id = ?", (data.modelo_id,)
        ).fetchone()
        if modelo is None:
            raise HTTPException(400, "Modelo inexistente")

        codigo_orden = data.codigo_orden
        if not codigo_orden:
            n = conn.execute("SELECT COUNT(*) AS n FROM orden").fetchone()["n"]
            codigo_orden = f"{modelo['codigo']}-{n + 1:03d}"
        if conn.execute(
            "SELECT 1 FROM orden WHERE codigo_orden = ?", (codigo_orden,)
        ).fetchone():
            raise HTTPException(400, f"Ya existe la orden '{codigo_orden}'")

        cur = conn.execute(
            """INSERT INTO orden (codigo_orden, modelo_id, cantidad,
                                  fecha_entrega_objetivo, notas)
               VALUES (?, ?, ?, ?, ?)""",
            (codigo_orden, data.modelo_id, data.cantidad,
             data.fecha_entrega_objetivo, data.notas),
        )
        orden_id = cur.lastrowid

        # Crear orden_proceso por cada proceso, copiando estimados * cantidad
        procesos = conn.execute("SELECT id FROM proceso ORDER BY orden").fetchall()
        for p in procesos:
            est = conn.execute(
                "SELECT minutos_estimados FROM modelo_proceso WHERE modelo_id = ? AND proceso_id = ?",
                (data.modelo_id, p["id"]),
            ).fetchone()
            minutos = (est["minutos_estimados"] if est else 0) * data.cantidad
            conn.execute(
                """INSERT INTO orden_proceso (orden_id, proceso_id, minutos_estimados)
                   VALUES (?, ?, ?)""",
                (orden_id, p["id"], minutos),
            )
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


@router.put("/{orden_id}")
def actualizar_orden(orden_id: int, data: OrdenUpdate):
    conn = get_connection()
    try:
        o = conn.execute("SELECT * FROM orden WHERE id = ?", (orden_id,)).fetchone()
        if o is None:
            raise HTTPException(404, "Orden no encontrada")

        nueva_cant = data.cantidad if data.cantidad is not None else o["cantidad"]
        conn.execute(
            """UPDATE orden SET cantidad = ?, fecha_entrega_objetivo = ?,
                                notas = ?, estado = ? WHERE id = ?""",
            (
                nueva_cant,
                data.fecha_entrega_objetivo
                if data.fecha_entrega_objetivo is not None
                else o["fecha_entrega_objetivo"],
                data.notas if data.notas is not None else o["notas"],
                data.estado if data.estado is not None else o["estado"],
                orden_id,
            ),
        )
        # Si cambió la cantidad, recalcular estimados por proceso
        if data.cantidad is not None and data.cantidad != o["cantidad"]:
            for p in conn.execute(
                "SELECT proceso_id FROM orden_proceso WHERE orden_id = ?", (orden_id,)
            ).fetchall():
                est = conn.execute(
                    "SELECT minutos_estimados FROM modelo_proceso WHERE modelo_id = ? AND proceso_id = ?",
                    (o["modelo_id"], p["proceso_id"]),
                ).fetchone()
                minutos = (est["minutos_estimados"] if est else 0) * nueva_cant
                conn.execute(
                    "UPDATE orden_proceso SET minutos_estimados = ? WHERE orden_id = ? AND proceso_id = ?",
                    (minutos, orden_id, p["proceso_id"]),
                )
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


@router.delete("/{orden_id}")
def eliminar_orden(orden_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM orden WHERE id = ?", (orden_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


# ---- Cronómetro ----
@router.post("/{orden_id}/procesos/{proceso_id}/iniciar")
def iniciar_cron(orden_id: int, proceso_id: int):
    conn = get_connection()
    try:
        op = _get_op(conn, orden_id, proceso_id)
        if op["cron_inicio"]:
            raise HTTPException(400, "El cronómetro ya está corriendo")
        ahora = _ahora()
        conn.execute(
            """UPDATE orden_proceso
               SET cron_inicio = ?, estado = 'en_progreso',
                   inicio_en = COALESCE(inicio_en, ?)
               WHERE id = ?""",
            (ahora, ahora, op["id"]),
        )
        conn.execute(
            "UPDATE orden SET estado = 'en_proceso' WHERE id = ? AND estado = 'pendiente'",
            (orden_id,),
        )
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


def _detener(conn, op_row) -> None:
    """Acumula el tramo en curso en minutos_reales y limpia cron_inicio."""
    if op_row["cron_inicio"]:
        delta = datetime.now(timezone.utc) - _parse(op_row["cron_inicio"])
        nuevos = op_row["minutos_reales"] + delta.total_seconds() / 60.0
        conn.execute(
            "UPDATE orden_proceso SET minutos_reales = ?, cron_inicio = NULL WHERE id = ?",
            (round(nuevos, 2), op_row["id"]),
        )


@router.post("/{orden_id}/procesos/{proceso_id}/pausar")
def pausar_cron(orden_id: int, proceso_id: int):
    conn = get_connection()
    try:
        op = _get_op(conn, orden_id, proceso_id)
        _detener(conn, op)
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


@router.post("/{orden_id}/procesos/{proceso_id}/terminar")
def terminar_proceso(orden_id: int, proceso_id: int):
    conn = get_connection()
    try:
        op = _get_op(conn, orden_id, proceso_id)
        _detener(conn, op)
        conn.execute(
            "UPDATE orden_proceso SET estado = 'terminado', fin_en = ? WHERE id = ?",
            (_ahora(), op["id"]),
        )
        # Si todos los procesos quedaron terminados, marcar orden entregada
        pend = conn.execute(
            "SELECT COUNT(*) AS n FROM orden_proceso WHERE orden_id = ? AND estado <> 'terminado'",
            (orden_id,),
        ).fetchone()["n"]
        if pend == 0:
            conn.execute(
                "UPDATE orden SET estado = 'entregado', terminado_en = ? WHERE id = ?",
                (_ahora(), orden_id),
            )
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()


@router.post("/{orden_id}/procesos/{proceso_id}/manual")
def set_minutos_manual(orden_id: int, proceso_id: int, data: MinutosManual):
    conn = get_connection()
    try:
        op = _get_op(conn, orden_id, proceso_id)
        conn.execute(
            "UPDATE orden_proceso SET minutos_reales = ?, cron_inicio = NULL WHERE id = ?",
            (round(data.minutos_reales, 2), op["id"]),
        )
        conn.commit()
        return _orden_dict(conn, orden_id)
    finally:
        conn.close()
