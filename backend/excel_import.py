"""Parser del Excel de Optimización de Cortes (hojas REQUERIMIENTO y OPTIMIZACION)."""
from __future__ import annotations

import io
import re
from typing import Optional

import openpyxl


def _es_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _txt(v) -> str:
    return ("" if v is None else str(v)).strip()


def parse_excel(contenido: bytes) -> dict:
    """Devuelve {nombre, stock_mm, kerf_mm, piezas[], tubos[]}.

    piezas: [{codigo, longitud_mm, cantidad}]
    tubos:  [{numero, stock_mm, sobrante_mm, cortes:[longitud_mm...]}]
    """
    wb = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True)

    req = _hoja(wb, ("REQUERIMIENTO", "REQUERIMIENTOS"))
    opt = _hoja(wb, ("OPTIMIZACION", "OPTIMIZACIÓN", "OPTIMIZACION "))

    stock_mm, kerf_mm = 6000, 5
    piezas, tubos = [], []

    if req is not None:
        stock_mm, kerf_mm = _stock_kerf(req, stock_mm, kerf_mm)
        piezas = _parse_requerimiento(req)
    if opt is not None:
        tubos = _parse_optimizacion(opt, stock_mm)

    return {
        "nombre": "",
        "stock_mm": stock_mm,
        "kerf_mm": kerf_mm,
        "piezas": piezas,
        "tubos": tubos,
    }


def _hoja(wb, nombres):
    titulos = {ws.title.strip().upper(): ws for ws in wb.worksheets}
    for n in nombres:
        if n.strip().upper() in titulos:
            return titulos[n.strip().upper()]
    return None


def _stock_kerf(ws, stock_def, kerf_def):
    """Busca 'Longitud de stock: 6000 mm | Kerf: 5 mm' en las primeras filas."""
    stock, kerf = stock_def, kerf_def
    for row in ws.iter_rows(min_row=1, max_row=4, values_only=True):
        for cell in row:
            t = _txt(cell)
            m = re.search(r"stock[:\s]+(\d+)", t, re.I)
            if m:
                stock = int(m.group(1))
            m2 = re.search(r"kerf[^\d]*(\d+)", t, re.I)
            if m2:
                kerf = int(m2.group(1))
    return stock, kerf


def _parse_requerimiento(ws) -> list[dict]:
    piezas = []
    for row in ws.iter_rows(values_only=True):
        if not row:
            continue
        c0 = _txt(row[0])
        if not c0 or c0.upper().startswith("TOTAL"):
            continue
        # Fila de datos: código en col0, longitud num en col1, cantidad num en col2
        if len(row) >= 3 and _es_num(row[1]) and _es_num(row[2]):
            # Evitar la fila de encabezado (col1 no numérica ya se filtró)
            if c0.upper() in ("CÓDIGO", "CODIGO"):
                continue
            piezas.append({
                "codigo": c0,
                "longitud_mm": int(row[1]),
                "cantidad": int(row[2]),
            })
    return piezas


def _parse_optimizacion(ws, stock_def) -> list[dict]:
    rows = list(ws.iter_rows(values_only=True))
    # Localizar fila de encabezado con 'TUBO'
    hdr_idx = None
    for i, row in enumerate(rows):
        if row and _txt(row[0]).upper().startswith("TUBO"):
            hdr_idx = i
            break
    if hdr_idx is None:
        return []

    header = rows[hdr_idx]
    # Columnas de control
    col_total = _buscar_col(header, ("TOTAL UTILIZADO", "TOTAL"))
    col_sobrante = _buscar_col(header, ("SOBRANTE",))
    # Los cortes van desde la col 2 hasta antes de 'TOTAL UTILIZADO'
    primer_corte = 2
    ultimo_corte = (col_total if col_total is not None else len(header))

    tubos = []
    for row in rows[hdr_idx + 1:]:
        if not row:
            continue
        c0 = _txt(row[0])
        if not c0 or c0.upper().startswith("TOTAL"):
            continue
        if not c0.upper().startswith("TUBO"):
            continue
        m = re.search(r"(\d+)", c0)
        numero = int(m.group(1)) if m else len(tubos) + 1
        stock_mm = int(row[1]) if len(row) > 1 and _es_num(row[1]) else stock_def
        sobrante = 0
        if col_sobrante is not None and col_sobrante < len(row) and _es_num(row[col_sobrante]):
            sobrante = int(row[col_sobrante])
        cortes = []
        for j in range(primer_corte, min(ultimo_corte, len(row))):
            v = row[j]
            if _es_num(v) and v > 0:
                cortes.append(int(v))
        tubos.append({
            "numero": numero,
            "stock_mm": stock_mm,
            "sobrante_mm": sobrante,
            "cortes": cortes,
        })
    return tubos


def _buscar_col(header, nombres) -> Optional[int]:
    for j, cell in enumerate(header):
        t = _txt(cell).upper()
        for n in nombres:
            if t == n.upper():
                return j
    return None
