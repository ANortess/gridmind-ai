
#!/usr/bin/env python3
"""
GridMind AI - Preparación automática de la Entrega 03.

Recopila las métricas reales del experimento de Machine Learning,
comprueba los archivos principales y genera informe_entrega03.json.

No vuelve a entrenar modelos ni modifica PostgreSQL.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# 1. RUTAS DEL PROYECTO
# ============================================================

ROOT = Path(__file__).resolve().parents[3]

ENTREGA_DIR = ROOT / "docs" / "entregas" / "03"
REPORTS_DIR = ROOT / "ml-service" / "reports"
MODELS_DIR = ROOT / "ml-service" / "models"
GOLD_DIR = ROOT / "data" / "processed" / "gold"

SALIDA = ENTREGA_DIR / "informe_entrega03.json"


# ============================================================
# 2. FUNCIONES AUXILIARES
# ============================================================

def leer_csv(nombre):
    """Leer un informe CSV obligatorio."""

    ruta = REPORTS_DIR / nombre

    if not ruta.exists():
        raise FileNotFoundError(
            f"Falta el informe: {ruta}\n"
            "Ejecuta primero los scripts de entrenamiento "
            "y análisis de errores."
        )

    return pd.read_csv(ruta)


def leer_json(ruta):
    """Leer un archivo JSON."""

    if not ruta.exists():
        raise FileNotFoundError(f"No existe: {ruta}")

    with ruta.open("r", encoding="utf-8") as archivo:
        return json.load(archivo)


def convertir_json(valor):
    """Convertir tipos de NumPy y pandas a JSON."""

    if isinstance(valor, np.integer):
        return int(valor)

    if isinstance(valor, np.floating):
        return float(valor)

    if isinstance(valor, np.ndarray):
        return valor.tolist()

    if isinstance(valor, (pd.Timestamp, datetime)):
        return valor.isoformat()

    raise TypeError(f"Tipo no serializable: {type(valor)}")


def verificar_archivos():
    """Comprobar los entregables principales."""

    archivos = {
        "documento_principal": (
            ENTREGA_DIR / "03_machine_learning.md"
        ),
        "gold": (
            GOLD_DIR / "dataset_gold_ml.csv"
        ),
        "informe_gold": (
            GOLD_DIR / "informe_gold_ml.json"
        ),
        "script_gold": (
            ROOT / "scripts" / "construir_gold.py"
        ),
        "baseline": (
            ROOT / "ml-service" / "src" / "baseline.py"
        ),
        "entrenamiento": (
            ROOT / "ml-service" / "src" / "entrenar_modelos.py"
        ),
        "analisis_errores": (
            ROOT / "ml-service" / "src" / "analizar_errores.py"
        ),
        "modelo_final": (
            MODELS_DIR / "modelo_final.joblib"
        ),
    }

    resultado = {}

    for nombre, ruta in archivos.items():
        resultado[nombre] = {
            "existe": ruta.exists(),
            "ruta": str(ruta.relative_to(ROOT)),
        }

    return resultado


# ============================================================
# 3. RECOPILACIÓN DE RESULTADOS
# ============================================================

def preparar_informe():

    print("\n" + "=" * 55)
    print("GRIDMIND AI - PREPARACIÓN ENTREGA 03")
    print("=" * 55)

    ENTREGA_DIR.mkdir(parents=True, exist_ok=True)

    # Resultados de los modelos.
    validacion = leer_csv(
        "comparacion_modelos_validacion.csv"
    )

    test = leer_csv(
        "comparacion_final_test.csv"
    )

    # Análisis de errores.
    errores_rango = leer_csv(
        "analisis_errores_por_rango.csv"
    )

    errores_hora = leer_csv(
        "analisis_errores_por_hora.csv"
    )

    errores_mes = leer_csv(
        "analisis_errores_por_mes.csv"
    )

    # Información del Gold.
    gold = leer_json(
        GOLD_DIR / "informe_gold_ml.json"
    )

    # Información del experimento.
    experimento = leer_json(
        REPORTS_DIR / "experimento_ml.json"
    )

    # Comprobar columnas esperadas.
    if not {"Modelo", "MAE Val"}.issubset(validacion.columns):
        raise ValueError(
            "El informe de validación no tiene las columnas esperadas."
        )

    if not {"Modelo", "MAE"}.issubset(test.columns):
        raise ValueError(
            "El informe de test no tiene las columnas esperadas."
        )

    # Seleccionar el ganador con validación, no con test.
    validacion = validacion.sort_values(
        "MAE Val",
        ascending=True,
    )

    ganador = str(validacion.iloc[0]["Modelo"])

    baseline_val = validacion[
        validacion["Modelo"] == "Baseline combinado"
    ]

    ganador_val = validacion[
        validacion["Modelo"] == ganador
    ]

    baseline_test = test[
        test["Modelo"] == "Baseline combinado"
    ]

    ganador_test = test[
        test["Modelo"] == ganador
    ]

    if any(
        tabla.empty
        for tabla in [
            baseline_val,
            ganador_val,
            baseline_test,
            ganador_test,
        ]
    ):
        raise ValueError(
            "No se encuentran los resultados del baseline "
            "o del modelo ganador."
        )

    mae_baseline_val = float(
        baseline_val.iloc[0]["MAE Val"]
    )

    mae_ganador_val = float(
        ganador_val.iloc[0]["MAE Val"]
    )

    mae_baseline_test = float(
        baseline_test.iloc[0]["MAE"]
    )

    mae_ganador_test = float(
        ganador_test.iloc[0]["MAE"]
    )

    mejora_val = (
        (mae_baseline_val - mae_ganador_val)
        / mae_baseline_val
        * 100
    )

    mejora_test = (
        (mae_baseline_test - mae_ganador_test)
        / mae_baseline_test
        * 100
    )

    # Comprobar que coincide con el experimento original.
    if experimento.get("ganador") != ganador:
        raise ValueError(
            "El ganador del CSV no coincide con experimento_ml.json."
        )

    archivos = verificar_archivos()

    informe = {
        "proyecto": "GridMind AI",
        "entrega": "03 - Machine Learning",
        "fecha_generacion_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "problema": {
            "tipo": "Regresión supervisada",
            "objetivo": (
                "Predecir el precio horario del mercado eléctrico español"
            ),
            "unidad": "EUR/MWh",
            "horizonte": "Siguiente día UTC, 24 horas",
            "producto": (
                "Consulta de precios previstos para el MVP de GridMind AI"
            ),
        },

        "datos": {
            "fuente": "Gold derivado de e·sios y PostgreSQL",
            "dataset": "data/processed/gold/dataset_gold_ml.csv",
            "registros": gold["filas"],
            "variables_predictoras": len(
                experimento["features"]
            ),
            "observaciones_train": experimento[
                "observaciones"
            ]["train"],
            "observaciones_validation": experimento[
                "observaciones"
            ]["validation"],
            "observaciones_test": experimento[
                "observaciones"
            ]["test"],
        },

        "evaluacion": {
            "criterio_seleccion": "Menor MAE en validación",
            "metricas": [
                "MAE",
                "RMSE",
                "R2",
                "MedAE",
                "Bias",
                "Diferencia MAE Train/Validation",
            ],
            "mejor_modelo": ganador,
            "mejora_mae_validacion_pct": round(
                mejora_val, 4
            ),
            "mejora_mae_test_pct": round(
                mejora_test, 4
            ),
            "baseline_validacion_mae": mae_baseline_val,
            "ganador_validacion_mae": mae_ganador_val,
            "baseline_test": baseline_test.iloc[0].to_dict(),
            "ganador_test": ganador_test.iloc[0].to_dict(),
            "comparacion_validacion": validacion.to_dict(
                orient="records"
            ),
        },

        "analisis_errores": {
            "por_rango_precio": errores_rango.to_dict(
                orient="records"
            ),
            "por_hora": errores_hora.to_dict(
                orient="records"
            ),
            "por_mes": errores_mes.to_dict(
                orient="records"
            ),
        },

        "limitaciones": [
            "El modelo puede fallar ante cambios bruscos de precio.",
            "Se han detectado dificultades en precios negativos.",
            "La mejora de MAE frente al baseline en test es modesta.",
            "Las variables predictoras actuales usan calendario "
            "y precios históricos.",
            "La disponibilidad real de los precios históricos "
            "en el instante de emisión debe verificarse.",
            "La predicción se organiza por días UTC; el MVP "
            "deberá considerar el calendario Europe/Madrid.",
        ],

        "archivos_repositorio": archivos,
    }

    # Guardar el informe.
    with SALIDA.open("w", encoding="utf-8") as archivo:
        json.dump(
            informe,
            archivo,
            ensure_ascii=False,
            indent=2,
            default=convertir_json,
        )

    print("\n=== RESULTADOS PRINCIPALES ===")
    print(f"Modelo ganador: {ganador}")
    print(f"Registros Gold: {gold['filas']:,}")
    print(f"MAE Baseline Validation: {mae_baseline_val:.4f}")
    print(f"MAE Ganador Validation: {mae_ganador_val:.4f}")
    print(f"Mejora Validation: {mejora_val:.2f}%")
    print(f"MAE Baseline Test: {mae_baseline_test:.4f}")
    print(f"MAE Ganador Test: {mae_ganador_test:.4f}")
    print(f"Mejora Test: {mejora_test:.2f}%")

    print("\n=== COMPROBACIÓN DE ARCHIVOS ===")

    for nombre, datos in archivos.items():
        estado = "OK" if datos["existe"] else "FALTA"
        print(f"[{estado}] {nombre}")

    print("\n=== INFORME GENERADO ===")
    print(SALIDA)
    print("\nENTREGA 03 PREPARADA")


if __name__ == "__main__":
    preparar_informe()
