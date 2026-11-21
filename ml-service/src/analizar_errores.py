
#!/usr/bin/env python3
"""
GridMind AI - Análisis de errores del modelo seleccionado (Ridge Regression).

Entrega 03: Machine Learning.

Analiza:
- Métricas globales de Ridge frente al baseline.
- Errores según el rango de precio real.
- Errores por hora y por mes.
- Peores predicciones.
- Evolución temporal de precios reales y predichos.
- Distribución de los errores.

No entrena modelos ni modifica el Gold.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

REPORTS = ROOT / "ml-service" / "reports"
ENTRADA = REPORTS / "predicciones_modelo_final_test.csv"

ZONA_HORARIA = "Europe/Madrid"


# ============================================================
# 2. CARGA Y VALIDACIÓN
# ============================================================

def cargar_datos():
    """Leer las predicciones finales de test."""

    if not ENTRADA.exists():
        raise FileNotFoundError(
            f"No existe el archivo: {ENTRADA}\n"
            "Ejecuta primero ml-service/src/entrenar_modelos.py"
        )

    df = pd.read_csv(ENTRADA)

    columnas = [
        "fecha_objetivo_utc",
        "precio_real",
        "prediccion",
        "prediccion_baseline",
    ]

    faltantes = set(columnas) - set(df.columns)

    if faltantes:
        raise ValueError(f"Faltan columnas: {sorted(faltantes)}")

    df["fecha_objetivo_utc"] = pd.to_datetime(
        df["fecha_objetivo_utc"], utc=True
    )

    df = df.sort_values("fecha_objetivo_utc").reset_index(drop=True)

    if df[columnas].isna().any().any():
        raise ValueError("Existen valores nulos.")

    if df["fecha_objetivo_utc"].duplicated().any():
        raise ValueError("Existen fechas duplicadas.")

    numericas = [
        "precio_real",
        "prediccion",
        "prediccion_baseline",
    ]

    if not np.isfinite(df[numericas].to_numpy()).all():
        raise ValueError("Existen valores numéricos no finitos.")

    # Los errores se calculan como precio real menos predicción.
    df["error"] = df["precio_real"] - df["prediccion"]
    df["error_absoluto"] = df["error"].abs()
    df["error_cuadrado"] = df["error"] ** 2

    df["error_baseline"] = (
        df["precio_real"] - df["prediccion_baseline"]
    )
    df["error_baseline_abs"] = df["error_baseline"].abs()

    # Variables temporales para interpretar los errores.
    local = df["fecha_objetivo_utc"].dt.tz_convert(
        ZONA_HORARIA
    )

    df["hora_local"] = local.dt.hour
    df["mes_local"] = local.dt.month
    df["fecha_local"] = local.dt.date

    # Clasificación descriptiva según el precio REAL.
    condiciones = [
        df["precio_real"] < 0,
        (df["precio_real"] >= 0) & (df["precio_real"] < 50),
        (df["precio_real"] >= 50) & (df["precio_real"] < 100),
        (df["precio_real"] >= 100) & (df["precio_real"] < 150),
        df["precio_real"] >= 150,
    ]

    etiquetas = [
        "Negativo",
        "0 a 50",
        "50 a 100",
        "100 a 150",
        "150 o mas",
    ]

    df["rango_precio"] = np.select(
        condiciones,
        etiquetas,
        default="Sin clasificar",
    )

    print("\n=== DATOS CARGADOS ===")
    print(f"Predicciones analizadas: {len(df):,}")
    print(
        f"Periodo: {df['fecha_objetivo_utc'].min()} "
        f"hasta {df['fecha_objetivo_utc'].max()}"
    )

    return df


# ============================================================
# 3. MÉTRICAS GENERALES
# ============================================================

def calcular_metricas(real, prediccion):
    """Calcular métricas de regresión para un conjunto."""

    y = np.asarray(real, dtype=float)
    p = np.asarray(prediccion, dtype=float)

    if len(y) == 0:
        raise ValueError("No se pueden evaluar datos vacíos.")

    error = y - p
    mae = np.mean(np.abs(error))
    rmse = np.sqrt(np.mean(error ** 2))
    medae = np.median(np.abs(error))
    bias = np.mean(p - y)

    denominador = np.sum((y - y.mean()) ** 2)

    r2 = (
        1 - np.sum(error ** 2) / denominador
        if denominador > 0
        else np.nan
    )

    return {
        "observaciones": len(y),
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "MedAE": medae,
        "Bias": bias,
    }


def analizar_global(df):
    """Comparar el modelo ganador con el baseline."""

    ridge = calcular_metricas(
        df["precio_real"],
        df["prediccion"],
    )

    baseline = calcular_metricas(
        df["precio_real"],
        df["prediccion_baseline"],
    )

    tabla = pd.DataFrame([
        {"modelo": "Baseline combinado", **baseline},
        {"modelo": "Ridge", **ridge},
    ])

    tabla.to_csv(
        REPORTS / "analisis_metricas_globales.csv",
        index=False,
        float_format="%.6f",
    )

    mejora_mae = (
        (baseline["MAE"] - ridge["MAE"])
        / baseline["MAE"] * 100
    )

    mejora_rmse = (
        (baseline["RMSE"] - ridge["RMSE"])
        / baseline["RMSE"] * 100
    )

    print("\n=== COMPARACIÓN GLOBAL EN TEST ===")
    print(tabla.round(4).to_string(index=False))

    print(f"\nMejora MAE: {mejora_mae:.2f}%")
    print(f"Mejora RMSE: {mejora_rmse:.2f}%")

    return tabla


# ============================================================
# 4. ERRORES SEGÚN EL PRECIO REAL
# ============================================================

def analizar_rangos(df):
    """Comprobar si el modelo falla en precios bajos o altos."""

    filas = []

    orden = [
        "Negativo",
        "0 a 50",
        "50 a 100",
        "100 a 150",
        "150 o mas",
    ]

    for rango in orden:
        parte = df[df["rango_precio"] == rango]

        if parte.empty:
            continue

        mae_ridge = parte["error_absoluto"].mean()
        mae_baseline = parte["error_baseline_abs"].mean()

        mejora = (
            (mae_baseline - mae_ridge) / mae_baseline * 100
            if mae_baseline > 0 else np.nan
        )

        filas.append({
            "rango_precio": rango,
            "observaciones": len(parte),
            "MAE_Ridge": mae_ridge,
            "MAE_Baseline": mae_baseline,
            "mejora_pct": mejora,
            "error_maximo_Ridge": parte["error_absoluto"].max(),
        })

    tabla = pd.DataFrame(filas)

    tabla.to_csv(
        REPORTS / "analisis_errores_por_rango.csv",
        index=False,
        float_format="%.6f",
    )

    print("\n=== ERRORES POR RANGO DE PRECIO REAL ===")
    print(tabla.round(2).to_string(index=False))

    return tabla


# ============================================================
# 5. ERRORES POR HORA Y MES
# ============================================================

def analizar_temporal(df):
    """Estudiar el comportamiento de los errores por calendario."""

    por_hora = df.groupby("hora_local").agg(
        observaciones=("error_absoluto", "size"),
        MAE_Ridge=("error_absoluto", "mean"),
        MAE_Baseline=("error_baseline_abs", "mean"),
        Bias_Ridge=("error", lambda x: -x.mean()),
    ).reset_index()

    por_mes = df.groupby("mes_local").agg(
        observaciones=("error_absoluto", "size"),
        MAE_Ridge=("error_absoluto", "mean"),
        MAE_Baseline=("error_baseline_abs", "mean"),
        Bias_Ridge=("error", lambda x: -x.mean()),
    ).reset_index()

    por_hora.to_csv(
        REPORTS / "analisis_errores_por_hora.csv",
        index=False,
    )

    por_mes.to_csv(
        REPORTS / "analisis_errores_por_mes.csv",
        index=False,
    )

    print("\n=== ERRORES POR HORA LOCAL ===")
    print(por_hora.round(2).to_string(index=False))

    print("\n=== ERRORES POR MES LOCAL ===")
    print(por_mes.round(2).to_string(index=False))

    return por_hora, por_mes


# ============================================================
# 6. CASOS EXTREMOS
# ============================================================

def analizar_extremos(df):
    """Guardar las 20 predicciones con mayor error."""

    mayores = df.nlargest(20, "error_absoluto")

    columnas = [
        "fecha_objetivo_utc",
        "precio_real",
        "prediccion",
        "prediccion_baseline",
        "error",
        "error_absoluto",
    ]

    mayores[columnas].to_csv(
        REPORTS / "analisis_peores_predicciones.csv",
        index=False,
    )

    print("\n=== 10 PEORES PREDICCIONES RIDGE ===")
    print(
        mayores[columnas].head(10).round(2).to_string(index=False)
    )

    return mayores


# ============================================================
# 7. GRÁFICAS
# ============================================================

def generar_graficas(df, rangos, por_hora, por_mes):
    """Guardar gráficos en PNG para la memoria de la Entrega 03."""

    # Gráfico 1: Precio real frente a predicciones.
    # Se muestra una semana representativa del comienzo de test.
    semana = df.iloc[:168]

    plt.figure(figsize=(17, 6))

    plt.plot(
        semana["fecha_objetivo_utc"],
        semana["precio_real"],
        label="Precio real",
        linewidth=2,
    )

    plt.plot(
        semana["fecha_objetivo_utc"],
        semana["prediccion"],
        label="Ridge",
        linewidth=1.5,
    )

    plt.plot(
        semana["fecha_objetivo_utc"],
        semana["prediccion_baseline"],
        label="Baseline",
        linewidth=1,
        alpha=0.7,
    )

    plt.title("GridMind AI - Precio real vs predicho (primera semana de test)")
    plt.xlabel("Fecha UTC")
    plt.ylabel("Precio (€/MWh)")
    plt.legend()
    plt.grid(alpha=0.2)
    plt.xticks(rotation=25)
    plt.tight_layout()

    plt.savefig(
        REPORTS / "precio_real_vs_predicho.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 2: Distribución de errores de Ridge.
    plt.figure(figsize=(12, 5))

    plt.hist(
        df["error"],
        bins=60,
        edgecolor="black",
        alpha=0.8,
    )

    plt.axvline(0, color="red", linestyle="--")
    plt.title("Distribución de errores de Ridge en test")
    plt.xlabel("Error = Precio real - Predicción (€/MWh)")
    plt.ylabel("Frecuencia")
    plt.tight_layout()

    plt.savefig(
        REPORTS / "distribucion_errores_ridge.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 3: Comparación de errores según rango.
    posiciones = np.arange(len(rangos))
    ancho = 0.35

    plt.figure(figsize=(12, 5))

    plt.bar(
        posiciones - ancho / 2,
        rangos["MAE_Ridge"],
        width=ancho,
        label="Ridge",
    )

    plt.bar(
        posiciones + ancho / 2,
        rangos["MAE_Baseline"],
        width=ancho,
        label="Baseline",
    )

    plt.xticks(posiciones, rangos["rango_precio"])
    plt.ylabel("MAE (€/MWh)")
    plt.xlabel("Rango de precio real (€/MWh)")
    plt.title("Errores según el nivel de precio")
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        REPORTS / "errores_por_rango_precio.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 4: Errores por hora.
    plt.figure(figsize=(13, 5))

    plt.plot(
        por_hora["hora_local"],
        por_hora["MAE_Ridge"],
        marker="o",
        label="Ridge",
    )

    plt.plot(
        por_hora["hora_local"],
        por_hora["MAE_Baseline"],
        marker="o",
        label="Baseline",
    )

    plt.xticks(range(24))
    plt.xlabel("Hora local (Europe/Madrid)")
    plt.ylabel("MAE (€/MWh)")
    plt.title("Error medio según la hora")
    plt.grid(alpha=0.2)
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        REPORTS / "errores_por_hora.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 5: Errores por mes.
    plt.figure(figsize=(12, 5))

    plt.plot(
        por_mes["mes_local"],
        por_mes["MAE_Ridge"],
        marker="o",
        label="Ridge",
    )

    plt.plot(
        por_mes["mes_local"],
        por_mes["MAE_Baseline"],
        marker="o",
        label="Baseline",
    )

    plt.xticks(range(1, 13))
    plt.xlabel("Mes")
    plt.ylabel("MAE (€/MWh)")
    plt.title("Error medio según el mes")
    plt.grid(alpha=0.2)
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        REPORTS / "errores_por_mes.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 6: Dispersión real vs predicho.
    plt.figure(figsize=(8, 7))

    plt.scatter(
        df["precio_real"],
        df["prediccion"],
        alpha=0.08,
        s=9,
    )

    minimo = min(df["precio_real"].min(), df["prediccion"].min())
    maximo = max(df["precio_real"].max(), df["prediccion"].max())

    plt.plot(
        [minimo, maximo],
        [minimo, maximo],
        linestyle="--",
        color="red",
        label="Predicción perfecta",
    )

    plt.xlabel("Precio real (€/MWh)")
    plt.ylabel("Precio predicho (€/MWh)")
    plt.title("Ridge - Precio real vs precio predicho")
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        REPORTS / "dispersion_real_vs_predicho.png",
        dpi=160,
    )
    plt.close()

    print("\nSe han generado 6 gráficas en ml-service/reports/")


# ============================================================
# 8. EJECUCIÓN PRINCIPAL
# ============================================================

def main():
    print("\n" + "=" * 55)
    print("GRIDMIND AI - ANÁLISIS DE ERRORES")
    print("=" * 55)

    REPORTS.mkdir(parents=True, exist_ok=True)

    df = cargar_datos()

    analizar_global(df)
    rangos = analizar_rangos(df)
    por_hora, por_mes = analizar_temporal(df)
    analizar_extremos(df)

    generar_graficas(df, rangos, por_hora, por_mes)

    print("\n" + "=" * 55)
    print("ANÁLISIS COMPLETADO CORRECTAMENTE")
    print("=" * 55)
    print(f"Informes y gráficas guardados en: {REPORTS}")


if __name__ == "__main__":
    main()
