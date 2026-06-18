"""Contadores y línea de tiempo, global o filtrado por código de baranda."""
from datetime import datetime, timezone

from fastapi import APIRouter
from typing import Optional

from ..db import get_connection

router = APIRouter(prefix="/api/metricas", tags=["metricas"])


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def _real_vivo(op) -> float:
    base = op["minutos_reales"]
    if op["cron_inicio"]:
        delta = datetime.now(timezone.utc) - _parse(op["cron_inicio"])
        base += delta.total_seconds() / 60.0
    return base


@router.get("")
def metricas(codigo: Optional[str] = None):
    conn = get_connection()
    try:
        params = []
        filtro = ""
        if codigo:
            filtro = "WHERE m.codigo = ?"
            params.append(codigo)

        ops = conn.execute(
            f"""SELECT op.*, p.nombre AS proceso, p.orden AS proceso_orden
                FROM orden_proceso op
                JOIN orden o   ON o.id = op.orden_id
                JOIN modelo m  ON m.id = o.modelo_id
                JOIN proceso p ON p.id = op.proceso_id
                {filtro}""",
            params,
        ).fetchall()

        total_est = 0.0
        total_real = 0.0
        retraso = 0.0
        # Resumen por proceso (para la línea de tiempo)
        por_proceso: dict[int, dict] = {}
        for op in ops:
            rv = _real_vivo(op)
            total_est += op["minutos_estimados"]
            total_real += rv
            if op["estado"] == "terminado":
                retraso += rv - op["minutos_estimados"]

            key = op["proceso_orden"]
            d = por_proceso.setdefault(
                key,
                {
                    "proceso": op["proceso"],
                    "orden": op["proceso_orden"],
                    "estimado": 0.0,
                    "real": 0.0,
                    "terminados": 0,
                    "en_progreso": 0,
                    "pendientes": 0,
                    "total": 0,
                },
            )
            d["estimado"] += op["minutos_estimados"]
            d["real"] += rv
            d["total"] += 1
            if op["estado"] == "terminado":
                d["terminados"] += 1
            elif op["estado"] == "en_progreso":
                d["en_progreso"] += 1
            else:
                d["pendientes"] += 1

        # Conteo de órdenes (filtradas)
        ord_params = []
        ord_filtro = ""
        if codigo:
            ord_filtro = "WHERE m.codigo = ?"
            ord_params.append(codigo)
        ordenes = conn.execute(
            f"""SELECT o.estado, COUNT(*) AS n
                FROM orden o JOIN modelo m ON m.id = o.modelo_id
                {ord_filtro} GROUP BY o.estado""",
            ord_params,
        ).fetchall()
        conteo = {"pendiente": 0, "en_proceso": 0, "entregado": 0}
        for r in ordenes:
            conteo[r["estado"]] = r["n"]

        linea = sorted(por_proceso.values(), key=lambda x: x["orden"])
        for l in linea:
            l["estimado"] = round(l["estimado"], 2)
            l["real"] = round(l["real"], 2)

        total_procs = sum(l["total"] for l in linea)
        terminados = sum(l["terminados"] for l in linea)

        return {
            "codigo": codigo,
            "total_estimado": round(total_est, 2),
            "total_real": round(total_real, 2),
            "retraso": round(retraso, 2),
            "avance_pct": round(100 * terminados / total_procs, 1) if total_procs else 0,
            "linea_tiempo": linea,
            "ordenes": conteo,
            "ordenes_total": sum(conteo.values()),
        }
    finally:
        conn.close()
