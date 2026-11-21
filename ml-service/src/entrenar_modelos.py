
#!/usr/bin/env python3
"""
GridMind AI - Comparación completa de modelos de regresión.

Entrega 03: Machine Learning.

Modelos:
- Baseline combinado
- Ridge
- Random Forest (2 configuraciones)
- XGBoost (3 configuraciones)
- LightGBM

Evaluación:
- MAE
- RMSE
- R2
- MedAE
- Bias
- Diferencia MAE Train/Validation

El modelo se selecciona exclusivamente con validación.
El conjunto de test se utiliza únicamente para la evaluación final.
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    median_absolute_error,
    r2_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from xgboost import XGBRegressor
from lightgbm import LGBMRegressor


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

GOLD_PATH = (
    ROOT / "data" / "processed" / "gold" / "dataset_gold_ml.csv"
)

REPORTS_DIR = ROOT / "ml-service" / "reports"
MODELS_DIR = ROOT / "ml-service" / "models"

OBJETIVO = "precio_spot"
SEED = 42

FEATURES = [
    # Calendario
    "hora",
    "dia_semana",
    "mes",
    "fin_semana",

    # Variables cíclicas
    "hora_sin",
    "hora_cos",
    "semana_sin",
    "semana_cos",
    "mes_sin",
    "mes_cos",

    # Retardos históricos
    "precio_lag_48h",
    "precio_lag_72h",
    "precio_lag_168h",
    "precio_lag_336h",

    # Estadísticas móviles
    "precio_media_24h",
    "precio_std_24h",
    "precio_media_168h",
    "precio_std_168h",
]

BASELINE = "Baseline combinado"


# ============================================================
# 2. MÉTRICAS
# ============================================================

def calcular_metricas(y_real, y_pred):
    """Calcular métricas de regresión en precios €/MWh."""

    real = np.asarray(y_real, dtype=float)
    pred = np.asarray(y_pred, dtype=float)

    if len(real) != len(pred) or len(real) == 0:
        raise ValueError("Las predicciones tienen una longitud incorrecta.")

    if not np.isfinite(real).all() or not np.isfinite(pred).all():
        raise ValueError("Hay valores no finitos en las predicciones.")

    errores = real - pred

    return {
        "MAE": float(mean_absolute_error(real, pred)),
        "RMSE": float(np.sqrt(mean_squared_error(real, pred))),
        "R2": float(r2_score(real, pred)),
        "MedAE": float(median_absolute_error(real, pred)),
        "Bias": float(np.mean(pred - real)),
    }


def registrar_resultado(nombre, train_real, train_pred,
                        val_real, val_pred):
    """Crear una fila de comparación Train/Validation."""

    metricas_train = calcular_metricas(train_real, train_pred)
    metricas_val = calcular_metricas(val_real, val_pred)

    mae_train = metricas_train["MAE"]
    mae_val = metricas_val["MAE"]

    return {
        "Modelo": nombre,

        "MAE Train": mae_train,
        "MAE Val": mae_val,
        "Diferencia MAE": mae_val - mae_train,

        "RMSE Train": metricas_train["RMSE"],
        "RMSE Val": metricas_val["RMSE"],

        "R2 Train": metricas_train["R2"],
        "R2 Val": metricas_val["R2"],

        "MedAE Val": metricas_val["MedAE"],
        "Bias Val": metricas_val["Bias"],
    }


# ============================================================
# 3. CARGA Y VALIDACIÓN DEL GOLD
# ============================================================

def cargar_gold():
    """Cargar el dataset Gold y verificar su estructura."""

    if not GOLD_PATH.exists():
        raise FileNotFoundError(
            f"No existe el Gold:\n{GOLD_PATH}\n"
            "Ejecuta scripts/construir_gold.py."
        )

    df = pd.read_csv(GOLD_PATH)

    requeridas = (
        FEATURES
        + [
            OBJETIVO,
            "split",
            "fecha_objetivo_utc",
            "fecha_emision_utc",
        ]
    )

    faltantes = sorted(set(requeridas) - set(df.columns))

    if faltantes:
        raise ValueError(f"Faltan columnas: {faltantes}")

    df["fecha_objetivo_utc"] = pd.to_datetime(
        df["fecha_objetivo_utc"],
        utc=True,
    )

    df["fecha_emision_utc"] = pd.to_datetime(
        df["fecha_emision_utc"],
        utc=True,
    )

    df = df.sort_values("fecha_objetivo_utc").reset_index(drop=True)

    if df[requeridas].isna().any().any():
        raise ValueError("El Gold tiene valores nulos.")

    if not np.isfinite(df[FEATURES + [OBJETIVO]].to_numpy()).all():
        raise ValueError("El Gold tiene valores infinitos.")

    if df["fecha_objetivo_utc"].duplicated().any():
        raise ValueError("Existen fechas objetivo duplicadas.")

    if not (
        df["fecha_emision_utc"] < df["fecha_objetivo_utc"]
    ).all():
        raise ValueError("Hay emisiones posteriores a sus objetivos.")

    if set(df["split"].unique()) != {
        "train", "validation", "test"
    }:
        raise ValueError("Los splits del Gold no son válidos.")

    train = df[df["split"] == "train"].copy()
    val = df[df["split"] == "validation"].copy()
    test = df[df["split"] == "test"].copy()

    if not (
        train["fecha_objetivo_utc"].max()
        < val["fecha_objetivo_utc"].min()
        < val["fecha_objetivo_utc"].max()
        < test["fecha_objetivo_utc"].min()
    ):
        raise ValueError("Los splits no siguen orden cronológico.")

    print("\n=== DATASET GOLD ===")
    print(f"Total registros: {len(df):,}")
    print(f"Train: {len(train):,}")
    print(f"Validation: {len(val):,}")
    print(f"Test: {len(test):,}")
    print(f"Variables predictoras: {len(FEATURES)}")

    return train, val, test


# ============================================================
# 4. DEFINICIÓN DE MODELOS
# ============================================================

def definir_modelos():
    """Definir modelos y configuraciones reproducibles."""

    modelos = {

        "Ridge": Pipeline([
            ("scaler", StandardScaler()),
            ("regressor", Ridge(alpha=10.0)),
        ]),

        "Random Forest - profundidad 8": RandomForestRegressor(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=5,
            max_features=0.8,
            random_state=SEED,
            n_jobs=-1,
        ),

        "Random Forest - profundidad 16": RandomForestRegressor(
            n_estimators=200,
            max_depth=16,
            min_samples_leaf=5,
            max_features=0.8,
            random_state=SEED,
            n_jobs=-1,
        ),

        "XGBoost - profundidad 3": XGBRegressor(
            n_estimators=300,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=SEED,
            n_jobs=-1,
        ),

        "XGBoost - profundidad 5": XGBRegressor(
            n_estimators=350,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=SEED,
            n_jobs=-1,
        ),

        "XGBoost - profundidad 7": XGBRegressor(
            n_estimators=350,
            max_depth=7,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=SEED,
            n_jobs=-1,
        ),

        "LightGBM": LGBMRegressor(
            n_estimators=400,
            num_leaves=31,
            max_depth=-1,
            learning_rate=0.05,
            subsample=0.85,
            subsample_freq=1,
            colsample_bytree=0.85,
            min_child_samples=30,
            verbosity=-1,
            random_state=SEED,
            n_jobs=-1,
        ),
    }

    return modelos


# ============================================================
# 5. VISUALIZACIONES
# ============================================================

def crear_graficas(tabla):
    """Guardar gráficos para la Entrega 03."""

    ordenada = tabla.sort_values(
        "MAE Val",
        ascending=True,
    ).copy()

    # Gráfico 1: MAE de validación por modelo.
    plt.figure(figsize=(13, 6))

    colores = [
        "seagreen" if nombre == ordenada.iloc[0]["Modelo"]
        else "steelblue"
        for nombre in ordenada["Modelo"]
    ]

    barras = plt.barh(
        ordenada["Modelo"],
        ordenada["MAE Val"],
        color=colores,
    )

    plt.gca().invert_yaxis()
    plt.xlabel("MAE de validación (€/MWh)")
    plt.ylabel("Modelo")
    plt.title("GridMind AI - Comparación de modelos")

    for barra, valor in zip(barras, ordenada["MAE Val"]):
        plt.text(
            valor + 0.2,
            barra.get_y() + barra.get_height() / 2,
            f"{valor:.2f}",
            va="center",
        )

    plt.xlim(0, ordenada["MAE Val"].max() * 1.20)
    plt.tight_layout()

    plt.savefig(
        REPORTS_DIR / "comparacion_mae_modelos.png",
        dpi=160,
    )
    plt.close()

    # Gráfico 2: Train frente a Validation.
    posiciones = np.arange(len(ordenada))
    ancho = 0.36

    plt.figure(figsize=(14, 6))

    plt.bar(
        posiciones - ancho / 2,
        ordenada["MAE Train"],
        width=ancho,
        label="Train",
    )

    plt.bar(
        posiciones + ancho / 2,
        ordenada["MAE Val"],
        width=ancho,
        label="Validation",
    )

    plt.xticks(
        posiciones,
        ordenada["Modelo"],
        rotation=35,
        ha="right",
    )

    plt.ylabel("MAE (€/MWh)")
    plt.title("GridMind AI - Generalización y posible overfitting")
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        REPORTS_DIR / "overfitting_modelos.png",
        dpi=160,
    )
    plt.close()


# ============================================================
# 6. ENTRENAMIENTO Y COMPARACIÓN
# ============================================================

def main():

    inicio_total = time.perf_counter()

    print("\n" + "=" * 55)
    print("GRIDMIND AI - COMPARACIÓN DE MODELOS")
    print("=" * 55)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    train, val, test = cargar_gold()

    X_train = train[FEATURES]
    y_train = train[OBJETIVO]

    X_val = val[FEATURES]
    y_val = val[OBJETIVO]

    resultados = []
    modelos_entrenados = {}

    # --------------------------------------------------------
    # BASELINE
    # --------------------------------------------------------

    print("\nEvaluando baseline combinado...")

    pred_baseline_train = (
        train["precio_lag_48h"].to_numpy()
        + train["precio_lag_168h"].to_numpy()
    ) / 2

    pred_baseline_val = (
        val["precio_lag_48h"].to_numpy()
        + val["precio_lag_168h"].to_numpy()
    ) / 2

    resultado_baseline = registrar_resultado(
        BASELINE,
        y_train,
        pred_baseline_train,
        y_val,
        pred_baseline_val,
    )

    resultados.append(resultado_baseline)

    mae_baseline_val = resultado_baseline["MAE Val"]

    print(f"MAE Validation: {mae_baseline_val:.4f}")

    # --------------------------------------------------------
    # MODELOS DE MACHINE LEARNING
    # --------------------------------------------------------

    modelos = definir_modelos()

    for nombre, modelo in modelos.items():

        print("\n" + "-" * 55)
        print(f"Entrenando: {nombre}")

        inicio_modelo = time.perf_counter()

        # Entrenar únicamente con el conjunto train.
        modelo.fit(X_train, y_train)

        pred_train = modelo.predict(X_train)
        pred_val = modelo.predict(X_val)

        resultado = registrar_resultado(
            nombre,
            y_train,
            pred_train,
            y_val,
            pred_val,
        )

        resultados.append(resultado)
        modelos_entrenados[nombre] = modelo

        duracion = time.perf_counter() - inicio_modelo

        print(f"MAE Train: {resultado['MAE Train']:.4f}")
        print(f"MAE Validation: {resultado['MAE Val']:.4f}")
        print(f"RMSE Validation: {resultado['RMSE Val']:.4f}")
        print(f"R2 Validation: {resultado['R2 Val']:.4f}")
        print(f"Diferencia MAE: {resultado['Diferencia MAE']:.4f}")
        print(f"Duración: {duracion:.2f} segundos")

    # --------------------------------------------------------
    # TABLA FINAL DE VALIDACIÓN
    # --------------------------------------------------------

    tabla = pd.DataFrame(resultados)

    tabla["Mejora vs Baseline (%)"] = (
        (mae_baseline_val - tabla["MAE Val"])
        / mae_baseline_val
        * 100
    )

    tabla = tabla.sort_values(
        "MAE Val",
        ascending=True,
    ).reset_index(drop=True)

    ruta_comparacion = (
        REPORTS_DIR / "comparacion_modelos_validacion.csv"
    )

    tabla.to_csv(
        ruta_comparacion,
        index=False,
        float_format="%.6f",
    )

    print("\n" + "=" * 55)
    print("TABLA COMPARATIVA - TRAIN VS VALIDATION")
    print("=" * 55)

    print(
        tabla.to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}",
        )
    )

    # --------------------------------------------------------
    # SELECCIÓN DEL GANADOR
    # --------------------------------------------------------

    ganador = str(tabla.iloc[0]["Modelo"])
    mejora = float(tabla.iloc[0]["Mejora vs Baseline (%)"])

    print("\n" + "=" * 55)
    print("SELECCIÓN DEL MEJOR MODELO")
    print("=" * 55)

    print(f"Ganador: {ganador}")
    print(f"MAE Validation: {tabla.iloc[0]['MAE Val']:.4f}")
    print(f"Mejora respecto al baseline: {mejora:.2f}%")

    # --------------------------------------------------------
    # EVALUACIÓN FINAL: TEST
    # --------------------------------------------------------

    # Importante: el ganador ya está decidido.
    # No se selecciona ni se ajusta ningún modelo con test.

    print("\n" + "=" * 55)
    print("EVALUACIÓN FINAL EN TEST")
    print("=" * 55)

    pred_baseline_test = (
        test["precio_lag_48h"].to_numpy()
        + test["precio_lag_168h"].to_numpy()
    ) / 2

    if ganador == BASELINE:
        pred_ganador_test = pred_baseline_test
    else:
        pred_ganador_test = modelos_entrenados[ganador].predict(
            test[FEATURES]
        )

    metricas_baseline_test = calcular_metricas(
        test[OBJETIVO],
        pred_baseline_test,
    )

    metricas_ganador_test = calcular_metricas(
        test[OBJETIVO],
        pred_ganador_test,
    )

    tabla_test = pd.DataFrame([
        {
            "Modelo": BASELINE,
            "Conjunto": "test",
            **metricas_baseline_test,
        },
        {
            "Modelo": ganador,
            "Conjunto": "test",
            **metricas_ganador_test,
        },
    ])

    # Evitar una fila duplicada si gana el baseline.
    tabla_test = tabla_test.drop_duplicates(
        subset=["Modelo"],
        keep="first",
    )

    print(
        tabla_test.to_string(
            index=False,
            float_format=lambda x: f"{x:.4f}",
        )
    )

    tabla_test.to_csv(
        REPORTS_DIR / "comparacion_final_test.csv",
        index=False,
        float_format="%.6f",
    )

    mejora_test = (
        (
            metricas_baseline_test["MAE"]
            - metricas_ganador_test["MAE"]
        )
        / metricas_baseline_test["MAE"]
        * 100
    )

    print(f"\nMejora MAE en test: {mejora_test:.2f}%")

    # --------------------------------------------------------
    # PREDICCIONES Y ANÁLISIS DE ERRORES
    # --------------------------------------------------------

    predicciones = pd.DataFrame({
        "fecha_objetivo_utc": test["fecha_objetivo_utc"],
        "precio_real": test[OBJETIVO],
        "prediccion": pred_ganador_test,
        "prediccion_baseline": pred_baseline_test,
    })

    predicciones["error"] = (
        predicciones["precio_real"]
        - predicciones["prediccion"]
    )

    predicciones["error_absoluto"] = (
        predicciones["error"].abs()
    )

    predicciones["error_baseline_abs"] = (
        predicciones["precio_real"]
        - predicciones["prediccion_baseline"]
    ).abs()

    predicciones.to_csv(
        REPORTS_DIR / "predicciones_modelo_final_test.csv",
        index=False,
    )

    mayores_errores = predicciones.nlargest(
        20,
        "error_absoluto",
    )

    mayores_errores.to_csv(
        REPORTS_DIR / "mayores_errores_test.csv",
        index=False,
    )

    print("\n=== 10 MAYORES ERRORES EN TEST ===")
    print(
        mayores_errores[
            [
                "fecha_objetivo_utc",
                "precio_real",
                "prediccion",
                "error_absoluto",
            ]
        ].head(10).to_string(index=False)
    )

    # --------------------------------------------------------
    # GUARDAR MODELO
    # --------------------------------------------------------

    ruta_modelo = MODELS_DIR / "modelo_final.joblib"

    if ganador != BASELINE:

        paquete_modelo = {
            "modelo": modelos_entrenados[ganador],
            "nombre": ganador,
            "features": FEATURES,
            "objetivo": OBJETIVO,
            "horizonte": "siguiente día UTC",
            "fecha_entrenamiento": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        joblib.dump(paquete_modelo, ruta_modelo)

        print(f"\nModelo guardado: {ruta_modelo}")

    else:
        print(
            "\nHa ganado el baseline: no se guarda "
            "un nuevo modelo entrenado."
        )

        if ruta_modelo.exists():
            print(
                "Aviso: existe un modelo_final.joblib anterior; "
                "no representa necesariamente al ganador actual."
            )

    # --------------------------------------------------------
    # GUARDAR GRÁFICAS E INFORME
    # --------------------------------------------------------

    crear_graficas(tabla)

    informe = {
        "proyecto": "GridMind AI",
        "entrega": "03_machine_learning",
        "fecha_ejecucion_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "gold": str(GOLD_PATH),
        "objetivo": OBJETIVO,
        "features": FEATURES,
        "semilla": SEED,
        "criterio_seleccion": "Menor MAE de validación",
        "ganador": ganador,
        "mae_baseline_validacion": mae_baseline_val,
        "mae_ganador_validacion": float(
            tabla.iloc[0]["MAE Val"]
        ),
        "mejora_validacion_pct": mejora,
        "metricas_baseline_test": metricas_baseline_test,
        "metricas_ganador_test": metricas_ganador_test,
        "mejora_test_pct": mejora_test,
        "observaciones": {
            "train": len(train),
            "validation": len(val),
            "test": len(test),
        },
        "modelos_evaluados": tabla.to_dict(
            orient="records"
        ),
        "limitaciones": [
            "Gold horario con horizonte del siguiente día UTC.",
            "Se usan únicamente calendario y precios históricos.",
            "Disponibilidad real de publicación pendiente de validar.",
            "No se incluyen todavía predicciones meteorológicas "
            "ni energéticas.",
        ],
    }

    with (
        REPORTS_DIR / "experimento_ml.json"
    ).open("w", encoding="utf-8") as archivo:
        json.dump(
            informe,
            archivo,
            ensure_ascii=False,
            indent=2,
        )

    duracion_total = time.perf_counter() - inicio_total

    print("\n" + "=" * 55)
    print("EXPERIMENTO FINALIZADO CORRECTAMENTE")
    print("=" * 55)

    print(f"Modelos comparados: {len(tabla)}")
    print(f"Ganador: {ganador}")
    print(f"Duración total: {duracion_total:.2f} segundos")
    print(f"Resultados: {REPORTS_DIR}")
    print("Listo para documentar la Entrega 03.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        raise
