"""Parseo de archivos CSV/Excel con códigos de baranda.

Formato esperado (flexible): columnas Código, Longitud (mm), Cantidad.
- CSV: detecta el separador (`;` o `,`); admite separador de miles con coma.
- Excel: lee la primera hoja con openpyxl.
El TOTAL se recalcula (longitud × cantidad), así que la columna TOTAL del
archivo se ignora si existe.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata


def _norm(s) -> str:
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.strip().upper()


def _to_int(v):
    """Convierte '1,977' / '1977' / 1977.0 a 1977. Devuelve None si no hay número."""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    # Quitar separadores de miles (coma/punto/espacio); las longitudes son enteros (mm).
    s = s.replace(" ", "").replace(",", "").replace(".", "")
    m = re.search(r"-?\d+", s)
    return int(m.group()) if m else None


def _mapear_cabecera(fila) -> dict:
    """Devuelve {campo: indice} si la fila parece una cabecera con nombres conocidos."""
    idx: dict[str, int] = {}
    for i, h in enumerate(fila):
        n = _norm(h)
        if not n:
            continue
        if "COD" in n and "codigo" not in idx:
            idx["codigo"] = i
        elif "LONG" in n and "longitud" not in idx:
            idx["longitud"] = i
        elif "CANT" in n and "cantidad" not in idx:
            idx["cantidad"] = i
    return idx


def _filas_a_codigos(filas: list[list]) -> list[dict]:
    filas = [f for f in filas if any(str(c).strip() for c in f if c is not None)]
    if not filas:
        return []

    idx = _mapear_cabecera(filas[0])
    if idx.get("codigo") is not None:
        # La primera fila es cabecera; los datos empiezan en la 2ª.
        datos = filas[1:]
        i_cod = idx["codigo"]
        i_long = idx.get("longitud", 1)
        i_cant = idx.get("cantidad", 2)
    else:
        # Sin cabecera reconocible: posicional [codigo, longitud, cantidad].
        datos = filas
        i_cod, i_long, i_cant = 0, 1, 2

    out: list[dict] = []
    for f in datos:
        def cell(i):
            return f[i] if i < len(f) else None

        codigo = str(cell(i_cod) or "").strip()
        if not codigo or _norm(codigo).startswith("TOTAL"):
            continue
        longitud = _to_int(cell(i_long))
        if not longitud or longitud <= 0:
            continue
        cantidad = _to_int(cell(i_cant)) or 1
        if cantidad <= 0:
            cantidad = 1
        out.append({"codigo": codigo, "longitud_mm": longitud, "cantidad": cantidad})
    return out


def _parse_csv(content: bytes) -> list[list]:
    text = content.decode("utf-8-sig", errors="replace")
    # Detectar separador: si hay más ';' que ',' usar ';' (caso típico con miles por coma).
    delim = ";" if text.count(";") >= text.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    return [list(r) for r in reader]


def _parse_excel(content: bytes) -> list[list]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    ws = wb.active
    return [list(row) for row in ws.iter_rows(values_only=True)]


def parse_codigos_file(filename: str, content: bytes) -> list[dict]:
    nombre = (filename or "").lower()
    if nombre.endswith((".xlsx", ".xlsm", ".xls")):
        filas = _parse_excel(content)
    else:
        filas = _parse_csv(content)
    return _filas_a_codigos(filas)
