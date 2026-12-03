
"""
GridMind AI - Evaluación de dos jornadas históricas.

Compara predicciones Ridge ya guardadas con
precios SPOT reales de PostgreSQL.

Ejecutar desde la raíz TFM:
    python -u scripts/evaluar_dias_demo.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "ml-service" / "src")
)

from predecir import conectar_postgres

CARPETA_PREDICCIONES = (
    ROOT / "ml-service" / "predictions"
)

CARPETA_RESULTADOS = (
    ROOT / "ml-service" / "reports" / "demo"
)

FECHAS = [
    "2026-05-29",
    "2026-04-05",
]


def cargar_predicciones(fecha):
    archivo = (
        CARPETA_PREDICCIONES
        / f"prediccion_{fecha}.csv"
    )

    if not archivo.exists():
        raise FileNotFoundError(
            f"No existe el archivo: {archivo}"
        )

    datos = pd.read_csv(archivo)

    columnas = {
        "fecha_hora_utc",
        "precio_estimado_eur_mwh",
    }

    if not columnas.issubset(datos.columns):
        raise RuntimeError(
            f"Faltan columnas en {archivo.name}"
        )

    datos["fecha_hora_utc"] = pd.to_datetime(
        datos["fecha_hora_utc"],
        utc=True
    )

    datos["precio_estimado_eur_mwh"] = (
        pd.to_numeric(
            datos["precio_estimado_eur_mwh"],
            errors="coerce"
        )
    )

    return datos[
        [
            "fecha_hora_utc",
            "precio_estimado_eur_mwh",
        ]
    ]


def cargar_precios_reales(conexion, fecha):
    inicio = pd.Timestamp(fecha, tz="UTC")
    fin = inicio + pd.Timedelta(days=1)

    consulta = """
        SELECT
            DATE_TRUNC('hour', fecha_utc)
                AS fecha_hora_utc,
            AVG(valor::double precision)
                AS precio_real_eur_mwh
        FROM public.mediciones
        WHERE indicator_id = 600
          AND geo_id = 3
          AND fecha_utc >= %s
          AND fecha_utc < %s
          AND valor IS NOT NULL
        GROUP BY DATE_TRUNC('hour', fecha_utc)
        ORDER BY fecha_hora_utc
    """

    with conexion.cursor() as cursor:
        cursor.execute(
            consulta,
            (
                inicio.to_pydatetime(),
                fin.to_pydatetime(),
            )
        )
        filas = cursor.fetchall()

    datos = pd.DataFrame(
        filas,
        columns=[
            "fecha_hora_utc",
            "precio_real_eur_mwh",
        ]
    )

    datos["fecha_hora_utc"] = pd.to_datetime(
        datos["fecha_hora_utc"],
        utc=True
    )

    datos["precio_real_eur_mwh"] = (
        pd.to_numeric(
            datos["precio_real_eur_mwh"],
            errors="coerce"
        )
    )

    return datos


def evaluar_fecha(conexion, fecha):
    predicciones = cargar_predicciones(fecha)

    reales = cargar_precios_reales(
        conexion,
        fecha
    )

    comparacion = pd.merge(
        predicciones,
        reales,
        on="fecha_hora_utc",
        how="inner",
        validate="one_to_one",
    )

    comparacion = comparacion.dropna(
        subset=[
            "precio_estimado_eur_mwh",
            "precio_real_eur_mwh",
        ]
    ).sort_values("fecha_hora_utc")

    if (
        len(predicciones) != 24
        or len(reales) != 24
        or len(comparacion) != 24
    ):
        raise RuntimeError(
            f"{fecha}: se esperaban 24 horas "
            "completas y emparejadas. "
            f"Predichas: {len(predicciones)}, "
            f"reales: {len(reales)}, "
            f"comparadas: {len(comparacion)}."
        )

    errores = (
        comparacion["precio_estimado_eur_mwh"]
        - comparacion["precio_real_eur_mwh"]
    )

    comparacion["error_eur_mwh"] = errores
    comparacion["error_absoluto_eur_mwh"] = (
        errores.abs()
    )

    # Formato horario para nuestra demo española.
    comparacion["hora_espana"] = (
        comparacion["fecha_hora_utc"]
        .dt.tz_convert("Europe/Madrid")
        .dt.strftime("%d/%m/%Y %H:%M %Z")
    )

    mae = float(errores.abs().mean())

    rmse = float(
        np.sqrt(np.mean(np.square(errores)))
    )

    reales_negativos = int(
        (
            comparacion["precio_real_eur_mwh"] < 0
        ).sum()
    )

    predichos_negativos = int(
        (
            comparacion["precio_estimado_eur_mwh"] < 0
        ).sum()
    )

    CARPETA_RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    archivo_salida = (
        CARPETA_RESULTADOS
        / f"comparacion_{fecha}.csv"
    )

    comparacion.to_csv(
        archivo_salida,
        index=False,
        encoding="utf-8-sig",
        float_format="%.4f",
    )

    print(f"\n{'=' * 50}")
    print(f"JORNADA UTC: {fecha}")
    print("=" * 50)

    print(
        f"Horas comparadas: {len(comparacion)}"
    )

    print(
        "Precio medio real: "
        f"{comparacion['precio_real_eur_mwh'].mean():.2f} EUR/MWh"
    )

    print(
        "Precio medio Ridge: "
        f"{comparacion['precio_estimado_eur_mwh'].mean():.2f} EUR/MWh"
    )

    print(f"MAE: {mae:.2f} EUR/MWh")
    print(f"RMSE: {rmse:.2f} EUR/MWh")

    print(
        f"Horas negativas reales: {reales_negativos}"
    )

    print(
        f"Horas negativas Ridge: {predichos_negativos}"
    )

    print(f"Archivo guardado: {archivo_salida}")

    return {
        "fecha_utc": fecha,
        "horas": len(comparacion),
        "mae": mae,
        "rmse": rmse,
        "horas_negativas_reales": reales_negativos,
        "horas_negativas_ridge": predichos_negativos,
    }


def main():
    print(
        "\nGRIDMIND AI - EVALUACION DE RIDGE"
    )

    conexion = conectar_postgres()

    try:
        resultados = [
            evaluar_fecha(conexion, fecha)
            for fecha in FECHAS
        ]
    finally:
        conexion.close()

    resumen = pd.DataFrame(resultados)

    archivo_resumen = (
        CARPETA_RESULTADOS
        / "resumen_evaluacion.csv"
    )

    resumen.to_csv(
        archivo_resumen,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nRESUMEN FINAL")
    print(
        resumen.to_string(
            index=False,
            float_format=lambda x: f"{x:.2f}"
        )
    )

    print(
        "\nNota: evaluación descriptiva de "
        "predicciones históricas simuladas. "
        "Debe verificarse que las fechas "
        "estén fuera del entrenamiento antes "
        "de presentarla como prueba independiente."
    )


if __name__ == "__main__":
    main()
