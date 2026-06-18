"""Datos de ejemplo opcionales. Ejecutar:  python -m backend.seed"""
from .db import get_connection, init_db

MODELOS_DEMO = [
    # codigo, nombre, descripcion, {proceso_nombre: minutos}
    ("B-100", "Baranda recta 1m", "Baranda estándar de 1 metro",
     {"cortado": 45, "armado": 60, "soldadura": 90, "arenado": 30, "pintado": 40}),
    ("B-200", "Baranda curva 1.5m", "Baranda con curva",
     {"cortado": 70, "armado": 90, "soldadura": 120, "arenado": 40, "pintado": 50}),
]


def main() -> None:
    init_db()
    conn = get_connection()
    try:
        procesos = {r["nombre"]: r["id"] for r in conn.execute("SELECT id, nombre FROM proceso")}
        for codigo, nombre, desc, estimados in MODELOS_DEMO:
            if conn.execute("SELECT 1 FROM modelo WHERE codigo = ?", (codigo,)).fetchone():
                print(f"  ya existe {codigo}, omitido")
                continue
            cur = conn.execute(
                "INSERT INTO modelo (codigo, nombre, descripcion) VALUES (?, ?, ?)",
                (codigo, nombre, desc),
            )
            mid = cur.lastrowid
            for pnombre, minutos in estimados.items():
                conn.execute(
                    "INSERT INTO modelo_proceso (modelo_id, proceso_id, minutos_estimados) VALUES (?, ?, ?)",
                    (mid, procesos[pnombre], minutos),
                )
            print(f"  creado modelo {codigo}")
        conn.commit()
    finally:
        conn.close()
    print("Seed completado.")


if __name__ == "__main__":
    main()
