"""Proyección de fecha de fin repartiendo minutos sobre la jornada laboral."""
from __future__ import annotations

from datetime import datetime, time, timedelta


def proyectar_fin(
    inicio: datetime,
    minutos_restantes: float,
    horas_por_dia: float,
    dias_laborables: set[int],
    hora_inicio: time,
) -> datetime:
    """Devuelve el datetime estimado de fin a partir de `inicio`, consumiendo
    `minutos_restantes` dentro de ventanas laborales de `horas_por_dia` que
    empiezan a `hora_inicio` en los `dias_laborables` (ISO: 1=lunes..7=domingo).
    """
    if minutos_restantes <= 0:
        return inicio
    if not dias_laborables or horas_por_dia <= 0:
        return inicio + timedelta(minutes=minutos_restantes)

    cap_dia = horas_por_dia * 60.0
    cur = inicio
    restante = float(minutos_restantes)
    guard = 0
    while restante > 1e-6 and guard < 4000:
        guard += 1
        if cur.isoweekday() in dias_laborables:
            ini = datetime.combine(cur.date(), hora_inicio)
            fin = ini + timedelta(minutes=cap_dia)
            if cur < ini:
                cur = ini
            if cur < fin:
                disp = (fin - cur).total_seconds() / 60.0
                usar = min(disp, restante)
                cur = cur + timedelta(minutes=usar)
                restante -= usar
                if restante <= 1e-6:
                    return cur
        # pasar al inicio del siguiente día
        sig = cur.date() + timedelta(days=1)
        cur = datetime.combine(sig, hora_inicio)
    return cur


def parse_dias(texto: str) -> set[int]:
    out = set()
    for p in (texto or "").split(","):
        p = p.strip()
        if p.isdigit():
            out.add(int(p))
    return out or {1, 2, 3, 4, 5}


def parse_hora(texto: str) -> time:
    try:
        h, m = (texto or "08:00").split(":")
        return time(int(h), int(m))
    except Exception:
        return time(8, 0)
