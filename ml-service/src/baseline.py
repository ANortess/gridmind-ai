
"""GridMind AI - Baselines de predicción eléctrica."""

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

GOLD = ROOT / "data" / "processed" / "gold" / "dataset_gold_ml.csv"
REPORTS = ROOT / "ml-service" / "reports"

COLUMNAS = [
    "fecha_objetivo_utc",
    "precio_spot",
    "precio_lag_48h",
    "precio_lag_168h",
    "split",
]


def calcular_metricas(y_real, y_predicho):
    """Calcular métricas de regresión sin dependencias adicionales."""
    real = np.asarray(y_real, dtype=float)
    pred = np.asarray(y_predicho, dtype=float)

    errores = real - pred
    mae = np.mean(np.abs(errores))
    rmse = np.sqrt(np.mean(errores ** 2))

    suma_cuadrados = np.sum(errores ** 2)
    suma_total = np.sum((real - np.mean(real)) ** 2)

    r2 = 1 - suma_cuadrados / suma_total if suma_total > 0 else np.nan

    return {
        "MAE": round(float(mae), 4),
        "RMSE": round(float(rmse), 4),
        "R2": round(float(r2), 4),
    }


def main():
    print("\n=== GRIDMIND AI - BASELINES ===")

    if not GOLD.exists():
        raise FileNotFoundError(
            f"No existe el Gold: {GOLD}\n"
            "Ejecuta primero scripts/construir_gold.py"
        )

    REPORTS.mkdir(parents=True, exist_ok=True)

    # Cargar el Gold ya preparado.
    df = pd.read_csv(
        GOLD,
        usecols=COLUMNAS,
        parse_dates=["fecha_objetivo_utc"],
    )

    df = df.sort_values("fecha_objetivo_utc").reset_index(drop=True)

    if df[COLUMNAS].isna().any().any():
        raise RuntimeError("El Gold contiene valores nulos.")

    if df["fecha_objetivo_utc"].duplicated().any():
        raise RuntimeError("Existen fechas objetivo duplicadas.")

    if set(df["split"].unique()) != {"train", "validation", "test"}:
        raise RuntimeError("Los conjuntos train/validation/test no son válidos.")

    # Crear predicciones sin entrenar modelos.
    df["baseline_48h"] = df["precio_lag_48h"]
    df["baseline_168h"] = df["precio_lag_168h"]

    df["baseline_combinado"] = (df["precio_lag_48h"] + df["precio_lag_168h"]) / 2

    modelos = [
        "baseline_48h",
        "baseline_168h",
        "baseline_combinado",
    ]

    # Evaluar primero en validación.
    validacion = df[df["split"] == "validation"]
    resultados_validacion = []

    for modelo in modelos:
        metricas = calcular_metricas(
            validacion["precio_spot"],
            validacion[modelo],
        )

        resultados_validacion.append({
            "modelo": modelo,
            "conjunto": "validation",
            "observaciones": len(validacion),
            **metricas,
        })

    tabla_validacion = pd.DataFrame(resultados_validacion)
    tabla_validacion = tabla_validacion.sort_values("MAE")

    print("\n=== RESULTADOS DE VALIDACIÓN ===")
    print(tabla_validacion.to_string(index=False))

    # Seleccionar exclusivamente por MAE de validación.
    mejor_modelo = tabla_validacion.iloc[0]["modelo"]

    print(f"\nMejor baseline según validación: {mejor_modelo}")

    # Evaluar el baseline seleccionado en test.
    test = df[df["split"] == "test"].copy()

    metricas_test = calcular_metricas(
        test["precio_spot"],
        test[mejor_modelo],
    )

    resultado_test = pd.DataFrame([{
        "modelo": mejor_modelo,
        "conjunto": "test",
        "observaciones": len(test),
        **metricas_test,
    }])

    print("\n=== RESULTADO DEL BASELINE EN TEST ===")
    print(resultado_test.to_string(index=False))

    # Guardar resultados de validación y test.
    comparacion = pd.concat(
        [tabla_validacion, resultado_test],
        ignore_index=True,
    )

    ruta_metricas = REPORTS / "metricas_baseline.csv"
    comparacion.to_csv(ruta_metricas, index=False)

    # Guardar predicciones y errores para posteriores gráficos.
    test["prediccion"] = test[mejor_modelo]
    test["error"] = test["precio_spot"] - test["prediccion"]
    test["error_absoluto"] = test["error"].abs()

    columnas_salida = [
        "fecha_objetivo_utc",
        "precio_spot",
        "prediccion",
        "error",
        "error_absoluto",
    ]

    ruta_predicciones = REPORTS / "predicciones_baseline_test.csv"
    test[columnas_salida].to_csv(ruta_predicciones, index=False)

    # Identificar los principales errores.
    print("\n=== 10 MAYORES ERRORES DEL BASELINE EN TEST ===")
    mayores_errores = test.nlargest(10, "error_absoluto")
    print(mayores_errores[columnas_salida].to_string(index=False))

    print("\n=== ARCHIVOS GENERADOS ===")
    print(ruta_metricas)
    print(ruta_predicciones)
    print("\nBASELINE FINALIZADO CORRECTAMENTE")


if __name__ == "__main__":
    main()
