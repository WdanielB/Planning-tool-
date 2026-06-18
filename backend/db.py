"""Conexión a Supabase (Postgres) con una capa de compatibilidad estilo sqlite3.

Los routers se escribieron para sqlite3 (placeholders `?`, `cur.lastrowid`,
`conn.execute(...).fetchone()`, filas tipo dict). Esta capa traduce eso a
psycopg para no tener que reescribirlos:

  - `?`            -> `%s`
  - `INSERT ...`   -> se le añade `RETURNING id` para emular `lastrowid`
  - filas          -> dicts (psycopg `dict_row`), compatibles con `dict(r)` y `r["x"]`

La cadena de conexión se lee de la variable de entorno DATABASE_URL
(normalmente desde el archivo .env en la raíz del proyecto).
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent.parent

# Carga .env si python-dotenv está disponible (opcional).
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ModuleNotFoundError:  # pragma: no cover
    pass

DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip()

# Procesos fijos en secuencia. Solo "cortado" se rastrea con cronómetro por ahora.
PROCESOS_SEED = [
    ("cortado", 1, 1),
    ("armado", 2, 0),
    ("soldadura", 3, 0),
    ("arenado", 4, 0),
    ("pintado", 5, 0),
]

# Configuración global por defecto (jornada y tiempo de corte)
CONFIG_DEFAULTS = {
    "minutos_por_corte": "1.5",
    "horas_por_dia": "8",
    "dias_laborables": "1,2,3,4,5",  # ISO: 1=lunes ... 7=domingo
    "hora_inicio": "08:00",
}

# Tablas sin columna `id` (no se les puede añadir RETURNING id).
_TABLAS_SIN_ID = {"config"}
_INSERT_RE = re.compile(r"^\s*insert\s+into\s+([a-z_][a-z0-9_]*)", re.IGNORECASE)


class _Cursor:
    """Imita lo justo de un cursor sqlite3: fetchone/fetchall/lastrowid + iteración."""

    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur)


class _Conn:
    """Envoltorio sobre una conexión psycopg con API estilo sqlite3."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql: str, params=()) -> _Cursor:
        q = sql.replace("?", "%s")
        lastrowid = None

        m = _INSERT_RE.match(sql)
        add_returning = (
            m is not None
            and m.group(1).lower() not in _TABLAS_SIN_ID
            and "returning" not in sql.lower()
        )
        if add_returning:
            q = q.rstrip().rstrip(";") + " RETURNING id"

        cur = self._conn.cursor()
        cur.execute(q, tuple(params) if params else None)

        if add_returning:
            row = cur.fetchone()
            lastrowid = row["id"] if row else None
        return _Cursor(cur, lastrowid)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def get_connection() -> _Conn:
    if not DATABASE_URL:
        raise RuntimeError(
            "Falta DATABASE_URL. Copia .env.example a .env y pega la cadena de "
            "conexión de tu proyecto Supabase (Dashboard -> Connect)."
        )
    # prepare_threshold=None desactiva los prepared statements del lado servidor,
    # para que también funcione con el pooler en modo "transaction" de Supabase.
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, prepare_threshold=None)
    return _Conn(conn)


def init_db() -> None:
    """Siembra procesos base y configuración. Las tablas ya existen en Supabase."""
    conn = get_connection()
    try:
        for nombre, orden, rastreado in PROCESOS_SEED:
            conn.execute(
                """INSERT INTO proceso (nombre, orden, es_rastreado)
                   VALUES (?, ?, ?)
                   ON CONFLICT (nombre) DO UPDATE SET
                       orden = excluded.orden,
                       es_rastreado = excluded.es_rastreado""",
                (nombre, orden, rastreado),
            )
        for clave, valor in CONFIG_DEFAULTS.items():
            conn.execute(
                "INSERT INTO config (clave, valor) VALUES (?, ?) ON CONFLICT (clave) DO NOTHING",
                (clave, valor),
            )
        conn.commit()
    finally:
        conn.close()
