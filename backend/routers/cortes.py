"""Módulo Cortado: configuración, importación de Excel, seguimiento de cortes,
eventos/paradas y proyección de fecha de entrega en vivo."""
from datetime import datetime

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..db import get_connection
from ..excel_import import parse_excel
from ..models import ConfigIn, EventoIn, TrabajoUpdate
from ..proyeccion import parse_dias, parse_hora, proyectar_fin

router = APIRouter(prefix="/api/cortes", tags=["cortes"])


def _ahora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _parse_dt(ts: str | None) -> datetime:
    if not ts:
        return datetime.now()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(ts, fmt)
        except ValueError:
            continue
    return datetime.now()


# ---------------- Configuración global ----------------
def _leer_config(conn) -> dict:
    rows = conn.execute("SELECT clave, valor FROM config").fetchall()
    return {r["clave"]: r["valor"] for r in rows}


@router.get("/config")
def get_config():
    conn = get_connection()
    try:
        return _leer_config(conn)
    finally:
        conn.close()


@router.put("/config")
def set_config(data: ConfigIn):
    conn = get_connection()
    try:
        for clave, valor in data.model_dump(exclude_none=True).items():
            conn.execute(
                "INSERT INTO config (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                (clave, str(valor)),
            )
        conn.commit()
        return _leer_config(conn)
    finally:
        conn.close()


# ---------------- Importación de Excel ----------------
@router.post("/importar")
async def importar(archivo: UploadFile = File(...), nombre: str = ""):
    contenido = await archivo.read()
    try:
        data = parse_excel(contenido)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"No se pudo leer el Excel: {e}")

    if not data["tubos"]:
        raise HTTPException(400, "No se encontró la hoja OPTIMIZACION con tubos/cortes.")

    conn = get_connection()
    try:
        cfg = _leer_config(conn)
        min_corte = float(cfg.get("minutos_por_corte", 1.5))
        nombre_trabajo = nombre.strip() or (archivo.filename or "Trabajo de corte")

        cur = conn.execute(
            """INSERT INTO corte_trabajo (nombre, stock_mm, kerf_mm, minutos_por_corte, fecha_inicio)
               VALUES (?, ?, ?, ?, ?)""",
            (nombre_trabajo, data["stock_mm"], data["kerf_mm"], min_corte, _ahora()),
        )
        trabajo_id = cur.lastrowid

        # Mapa longitud -> código (para etiquetar cada corte)
        long_codigo: dict[int, str] = {}
        for p in data["piezas"]:
            conn.execute(
                "INSERT INTO corte_pieza (trabajo_id, codigo, longitud_mm, cantidad) VALUES (?, ?, ?, ?)",
                (trabajo_id, p["codigo"], p["longitud_mm"], p["cantidad"]),
            )
            long_codigo.setdefault(p["longitud_mm"], p["codigo"])

        total_cortes = 0
        for t in data["tubos"]:
            tcur = conn.execute(
                "INSERT INTO corte_tubo (trabajo_id, numero, stock_mm, sobrante_mm) VALUES (?, ?, ?, ?)",
                (trabajo_id, t["numero"], t["stock_mm"], t["sobrante_mm"]),
            )
            tubo_id = tcur.lastrowid
            for pos, longitud in enumerate(t["cortes"], start=1):
                conn.execute(
                    """INSERT INTO corte (trabajo_id, tubo_id, posicion, longitud_mm, codigo)
                       VALUES (?, ?, ?, ?, ?)""",
                    (trabajo_id, tubo_id, pos, longitud, long_codigo.get(longitud)),
                )
                total_cortes += 1
        conn.commit()

        total_piezas = sum(p["cantidad"] for p in data["piezas"])
        return {
            "trabajo_id": trabajo_id,
            "tubos": len(data["tubos"]),
            "cortes": total_cortes,
            "piezas_requeridas": total_piezas,
            "advertencia": (
                f"El plan tiene {total_cortes} cortes y el requerimiento {total_piezas} piezas."
                if total_piezas and total_cortes != total_piezas else None
            ),
        }
    finally:
        conn.close()


# ---------------- Listado / detalle ----------------
@router.get("/trabajos")
def listar_trabajos():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, nombre, creado_en, estado FROM corte_trabajo ORDER BY creado_en DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["resumen"] = _resumen(conn, r["id"])
            out.append(d)
        return out
    finally:
        conn.close()


@router.get("/trabajos/{trabajo_id}")
def detalle(trabajo_id: int):
    conn = get_connection()
    try:
        t = conn.execute("SELECT * FROM corte_trabajo WHERE id = ?", (trabajo_id,)).fetchone()
        if t is None:
            raise HTTPException(404, "Trabajo no encontrado")
        tubos = conn.execute(
            "SELECT * FROM corte_tubo WHERE trabajo_id = ? ORDER BY numero", (trabajo_id,)
        ).fetchall()
        cortes = conn.execute(
            "SELECT * FROM corte WHERE trabajo_id = ? ORDER BY tubo_id, posicion", (trabajo_id,)
        ).fetchall()
        eventos = conn.execute(
            "SELECT * FROM corte_evento WHERE trabajo_id = ? ORDER BY ocurrido_en DESC", (trabajo_id,)
        ).fetchall()

        por_tubo: dict[int, list] = {}
        for c in cortes:
            por_tubo.setdefault(c["tubo_id"], []).append(dict(c))

        tubos_out = []
        for tubo in tubos:
            cs = por_tubo.get(tubo["id"], [])
            td = dict(tubo)
            td["cortes"] = cs
            td["cortes_total"] = len(cs)
            td["cortes_hechos"] = sum(1 for c in cs if c["estado"] == "cortado")
            tubos_out.append(td)

        return {
            **dict(t),
            "tubos": tubos_out,
            "eventos": [dict(e) for e in eventos],
            "resumen": _resumen(conn, trabajo_id),
        }
    finally:
        conn.close()


# ---------------- Resumen + proyección ----------------
def _resumen(conn, trabajo_id: int) -> dict:
    t = conn.execute("SELECT * FROM corte_trabajo WHERE id = ?", (trabajo_id,)).fetchone()
    cfg = _leer_config(conn)
    min_corte = t["minutos_por_corte"]

    total = conn.execute(
        "SELECT COUNT(*) AS n FROM corte WHERE trabajo_id = ?", (trabajo_id,)
    ).fetchone()["n"]
    hechos = conn.execute(
        "SELECT COUNT(*) AS n FROM corte WHERE trabajo_id = ? AND estado = 'cortado'",
        (trabajo_id,),
    ).fetchone()["n"]
    pendientes = total - hechos

    demoras = conn.execute(
        "SELECT COALESCE(SUM(minutos), 0) AS s FROM corte_evento WHERE trabajo_id = ?",
        (trabajo_id,),
    ).fetchone()["s"]

    est_total = total * min_corte
    realizado = hechos * min_corte
    if t["minutos_restantes_override"] is not None:
        restante = t["minutos_restantes_override"]
    else:
        restante = pendientes * min_corte

    # Trabajo efectivo total = ya realizado + lo que falta (con override si aplica)
    trabajo_efectivo = realizado + restante

    # Jornada
    horas_dia = float(cfg.get("horas_por_dia", 8))
    dias = parse_dias(cfg.get("dias_laborables", "1,2,3,4,5"))
    hora_ini = parse_hora(cfg.get("hora_inicio", "08:00"))

    inicio = _parse_dt(t["fecha_inicio"])

    # Entrega "plan": desde el inicio, solo el trabajo estimado original (sin demoras).
    fin_plan = proyectar_fin(inicio, est_total, horas_dia, dias, hora_ini)
    # Entrega proyectada (en vivo): trabajo efectivo + demoras registradas empujan la fecha.
    fin_proyectado = proyectar_fin(inicio, trabajo_efectivo + demoras, horas_dia, dias, hora_ini)

    retraso_dias = (fin_proyectado - fin_plan).total_seconds() / 86400.0

    return {
        "cortes_total": total,
        "cortes_hechos": hechos,
        "cortes_pendientes": pendientes,
        "avance_pct": round(100 * hechos / total, 1) if total else 0,
        "min_por_corte": min_corte,
        "minutos_estimado": round(est_total, 1),
        "minutos_realizado": round(realizado, 1),
        "minutos_restante": round(restante, 1),
        "override_activo": t["minutos_restantes_override"] is not None,
        "demoras_min": round(demoras, 1),
        "fecha_inicio": t["fecha_inicio"],
        "entrega_plan": fin_plan.strftime("%Y-%m-%d %H:%M"),
        "entrega_proyectada": fin_proyectado.strftime("%Y-%m-%d %H:%M"),
        "retraso_dias": round(retraso_dias, 2),
    }


# ---------------- Acciones de seguimiento ----------------
@router.post("/corte/{corte_id}/toggle")
def toggle_corte(corte_id: int):
    conn = get_connection()
    try:
        c = conn.execute("SELECT * FROM corte WHERE id = ?", (corte_id,)).fetchone()
        if c is None:
            raise HTTPException(404, "Corte no encontrado")
        if c["estado"] == "cortado":
            conn.execute(
                "UPDATE corte SET estado = 'pendiente', cortado_en = NULL WHERE id = ?", (corte_id,)
            )
        else:
            conn.execute(
                "UPDATE corte SET estado = 'cortado', cortado_en = ? WHERE id = ?",
                (_ahora(), corte_id),
            )
        conn.commit()
        return _resumen(conn, c["trabajo_id"])
    finally:
        conn.close()


@router.post("/tubo/{tubo_id}/marcar")
def marcar_tubo(tubo_id: int, hecho: bool = True):
    conn = get_connection()
    try:
        tubo = conn.execute("SELECT * FROM corte_tubo WHERE id = ?", (tubo_id,)).fetchone()
        if tubo is None:
            raise HTTPException(404, "Tubo no encontrado")
        if hecho:
            conn.execute(
                "UPDATE corte SET estado = 'cortado', cortado_en = ? WHERE tubo_id = ? AND estado <> 'cortado'",
                (_ahora(), tubo_id),
            )
        else:
            conn.execute(
                "UPDATE corte SET estado = 'pendiente', cortado_en = NULL WHERE tubo_id = ?",
                (tubo_id,),
            )
        conn.commit()
        return _resumen(conn, tubo["trabajo_id"])
    finally:
        conn.close()


# ---------------- Eventos / paradas ----------------
@router.post("/trabajos/{trabajo_id}/eventos")
def crear_evento(trabajo_id: int, data: EventoIn):
    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM corte_trabajo WHERE id = ?", (trabajo_id,)).fetchone():
            raise HTTPException(404, "Trabajo no encontrado")
        conn.execute(
            """INSERT INTO corte_evento (trabajo_id, tipo, minutos, descripcion, ocurrido_en)
               VALUES (?, ?, ?, ?, ?)""",
            (trabajo_id, data.tipo, data.minutos, data.descripcion, data.ocurrido_en or _ahora()),
        )
        conn.commit()
        return _resumen(conn, trabajo_id)
    finally:
        conn.close()


@router.delete("/eventos/{evento_id}")
def eliminar_evento(evento_id: int):
    conn = get_connection()
    try:
        e = conn.execute("SELECT trabajo_id FROM corte_evento WHERE id = ?", (evento_id,)).fetchone()
        if e is None:
            raise HTTPException(404, "Evento no encontrado")
        conn.execute("DELETE FROM corte_evento WHERE id = ?", (evento_id,))
        conn.commit()
        return _resumen(conn, e["trabajo_id"])
    finally:
        conn.close()


# ---------------- Editar trabajo (override, tiempo/corte, etc.) ----------------
@router.put("/trabajos/{trabajo_id}")
def actualizar_trabajo(trabajo_id: int, data: TrabajoUpdate):
    conn = get_connection()
    try:
        t = conn.execute("SELECT * FROM corte_trabajo WHERE id = ?", (trabajo_id,)).fetchone()
        if t is None:
            raise HTTPException(404, "Trabajo no encontrado")
        override = t["minutos_restantes_override"]
        if data.limpiar_override:
            override = None
        elif data.minutos_restantes_override is not None:
            override = data.minutos_restantes_override
        conn.execute(
            """UPDATE corte_trabajo SET nombre = ?, minutos_por_corte = ?,
                      fecha_inicio = ?, minutos_restantes_override = ? WHERE id = ?""",
            (
                data.nombre if data.nombre is not None else t["nombre"],
                data.minutos_por_corte if data.minutos_por_corte is not None else t["minutos_por_corte"],
                data.fecha_inicio if data.fecha_inicio is not None else t["fecha_inicio"],
                override,
                trabajo_id,
            ),
        )
        conn.commit()
        return detalle(trabajo_id)
    finally:
        conn.close()


@router.delete("/trabajos/{trabajo_id}")
def eliminar_trabajo(trabajo_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM corte_trabajo WHERE id = ?", (trabajo_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
