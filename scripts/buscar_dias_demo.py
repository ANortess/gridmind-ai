
"""
GridMind AI - Buscar jornadas para la demo Ridge.

Busca:
1. Un día con precios SPOT no negativos.
2. Un día con al menos una hora de precio negativo.

Usa el periodo de prueba del Ridge diario.
Solo consulta PostgreSQL. No modifica datos.

Ejecutar:
python -u scripts/buscar_dias_demo.py
"""

import sys
from pathlib import Path
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml-service" / "src"))

from predecir import conectar_postgres


def main():
    consulta = """
        WITH horas AS (
            SELECT
                (fecha_utc AT TIME ZONE 'UTC')::date AS dia,
                date_trunc('hour', fecha_utc) AS hora,
                AVG(valor) AS precio
            FROM public.mediciones
            WHERE indicator_id = 600
              AND geo_id = 3
              AND fecha_utc >= TIMESTAMPTZ
                  '2025-11-20 00:00:00+00'
              AND fecha_utc < TIMESTAMPTZ
                  '2026-11-19 00:00:00+00'
              AND valor IS NOT NULL
            GROUP BY 1, 2
        ),
        diarios AS (
            SELECT
                dia,
                COUNT(*) AS horas,
                ROUND(AVG(precio)::numeric, 2) AS media,
                ROUND(MIN(precio)::numeric, 2) AS minimo,
                ROUND(MAX(precio)::numeric, 2) AS maximo,
                COUNT(*) FILTER (
                    WHERE precio < 0
                ) AS horas_negativas
            FROM horas
            GROUP BY dia
            HAVING COUNT(*) = 24
        )
        SELECT
            dia, horas, media, minimo,
            maximo, horas_negativas
        FROM diarios
        ORDER BY dia;
    """

    with closing(conectar_postgres()) as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(consulta)
            filas = cursor.fetchall()

    normales = [
        fila for fila in filas
        if fila[5] == 0
        and 40 <= float(fila[2]) <= 150
    ]

    negativos = [
        fila for fila in filas
        if fila[5] > 0
        and str(fila[0]) not in (
            "2026-03-29",
            "2026-10-25",
        )
    ]

    print("\n=== GRIDMIND AI · CASOS PARA LA DEMO ===")
    print(f"Dias completos analizados: {len(filas)}")
    print(f"Dias normales candidatos: {len(normales)}")
    print(f"Dias con precios negativos: {len(negativos)}")

    if normales:
        normal = normales[len(normales) // 2]

        print("\n--- CASO A: DIA HABITUAL ---")
        print(f"Fecha UTC: {normal[0]}")
        print(f"Precio medio: {normal[2]} EUR/MWh")
        print(f"Precio minimo: {normal[3]} EUR/MWh")
        print(f"Precio maximo: {normal[4]} EUR/MWh")
    else:
        print("\nNo se encontro un dia normal con esos criterios.")

    if negativos:
        # Elegimos el día con mínimo más negativo.
        negativo = min(
            negativos,
            key=lambda fila: fila[3]
        )

        print("\n--- CASO B: PRECIOS NEGATIVOS ---")
        print(f"Fecha UTC: {negativo[0]}")
        print(f"Precio medio: {negativo[2]} EUR/MWh")
        print(f"Precio minimo: {negativo[3]} EUR/MWh")
        print(f"Precio maximo: {negativo[4]} EUR/MWh")
        print(f"Horas negativas: {negativo[5]}")
    else:
        print("\nNo se encontraron precios negativos.")

    print(
        "\nNOTA: son fechas UTC para coincidir "
        "con los bloques del modelo. En la demo "
        "mostraremos cada observacion en "
        "horario Europe/Madrid."
    )


if __name__ == "__main__":
    main()
