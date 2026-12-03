
"""
GridMind AI - Inspeccion de metadatos.

Solo realiza consultas SELECT.
No modifica ninguna tabla ni medicion.

Ejecutar desde la raiz TFM:

python -u scripts/inspeccionar_metadatos.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml-service" / "src"))

from predecir import conectar_postgres


INDICADORES = [
    600, 544, 1293, 542,
    12, 14, 1, 4, 9, 25,
    10037, 10043,
]


def main():
    conexion = conectar_postgres()

    try:
        with conexion.cursor() as cursor:

            print("\n=== TABLA INDICADORES ===")

            cursor.execute("""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'indicadores'
                ORDER BY ordinal_position
            """)

            columnas = cursor.fetchall()

            for nombre, tipo in columnas:
                print(f"{nombre}: {tipo}")

            if columnas:
                nombres = [fila[0] for fila in columnas]

                cursor.execute(
                    "SELECT * FROM public.indicadores LIMIT 3"
                )

                print("\n=== EJEMPLOS DE METADATOS ===")

                for fila in cursor.fetchall():
                    for nombre, valor in zip(nombres, fila):
                        print(f"{nombre}: {str(valor)[:250]}")
                    print("---")

            print("\n=== ZONAS POR INDICADOR ===")

            cursor.execute("""
                SELECT
                    indicator_id,
                    geo_id,
                    COUNT(*) AS mediciones,
                    MAX(fecha_utc) AS ultima_fecha
                FROM public.mediciones
                WHERE indicator_id = ANY(%s)
                GROUP BY indicator_id, geo_id
                ORDER BY indicator_id, geo_id
            """, (INDICADORES,))

            for indicador, geo, total, ultima in cursor:
                print(
                    f"Indicador {indicador} | "
                    f"Geo {geo} | "
                    f"{total:,} mediciones | "
                    f"Ultima: {ultima}"
                )

    finally:
        conexion.close()


if __name__ == "__main__":
    main()
