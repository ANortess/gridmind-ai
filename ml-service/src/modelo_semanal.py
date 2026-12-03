
"""
GridMind AI - Modelos de prediccion semanal.

Entrena siete modelos Ridge, uno por dia de anticipacion.
Cada modelo predice las 24 horas de su dia objetivo.

Desde TFM/:

    python -u ml-service/src/modelo_semanal.py --entrenar
    python -u ml-service/src/modelo_semanal.py --predecir

Requiere PostgreSQL y el entorno de ML instalado.

IMPORTANTE:
- Los datos futuros no se utilizan como predictores.
- La evaluacion es cronologica.
- La disponibilidad real de publicacion sigue pendiente
  de verificacion operativa.
"""

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.linear_model import Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from predecir import ROOT, FEATURES, conectar_postgres
from limpieza_predicciones import limpiar_predicciones


CARPETA_MODELOS = (
    ROOT / "ml-service" / "models" / "semanal"
)

CARPETA_REPORTES = (
    ROOT / "ml-service" / "reports" / "semanal"
)

CARPETA_PREDICCIONES = (
    ROOT / "ml-service" / "predictions" / "semanal"
)

INDICADOR = 600
GEO = 3

HORIZONTES = range(1, 8)
ALPHA_RIDGE = 10.0
DIAS_VALIDACION = 365
DIAS_TEST = 365
DIAS_SEPARACION = 7


def cargar_serie():
    """
    Carga el precio SPOT de Espana.

    Se valida la misma estructura horaria que en el Gold:
    una medicion en minuto 00, o cuatro mediciones
    en 00, 15, 30 y 45.

    El resultado contiene exactamente una fila por hora UTC.
    """

    conexion = conectar_postgres()

    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                """
                SELECT fecha_utc, valor
                FROM public.mediciones
                WHERE indicator_id = %s
                  AND geo_id = %s
                ORDER BY fecha_utc
                """,
                (INDICADOR, GEO),
            )
            filas = cursor.fetchall()
    finally:
        conexion.close()

    if not filas:
        raise RuntimeError(
            "No existen datos del indicador 600 y geo 3."
        )

    datos = pd.DataFrame(
        filas,
        columns=["fecha", "precio_spot"],
    )

    datos["fecha"] = pd.to_datetime(
        datos["fecha"],
        utc=True,
    )

    datos["precio_spot"] = pd.to_numeric(
        datos["precio_spot"],
        errors="coerce",
    )

    if (
        datos["precio_spot"].isna().any()
        or not np.isfinite(datos["precio_spot"]).all()
    ):
        raise RuntimeError(
            "Existen precios nulos o no finitos."
        )

    if datos["fecha"].duplicated().any():
        raise RuntimeError(
            "Existen timestamps duplicados."
        )

    datos["hora_utc"] = datos["fecha"].dt.floor("h")
    datos["minuto"] = datos["fecha"].dt.minute

    resumen = datos.groupby("hora_utc").agg(
        precio_spot=("precio_spot", "mean"),
        minutos=("minuto", lambda x: tuple(sorted(x))),
    )

    validos = {(0,), (0, 15, 30, 45)}

    invalidas = resumen[
        ~resumen["minutos"].isin(validos)
    ]

    if not invalidas.empty:
        raise RuntimeError(
            "Hay horas con mediciones incompletas:\n"
            f"{invalidas.head(10)}"
        )

    serie = (
        resumen["precio_spot"]
        .sort_index()
        .asfreq("h")
    )

    if serie.isna().any():
        raise RuntimeError(
            "Faltan horas en el historico. "
            "Actualiza y audita PostgreSQL."
        )

    print(
        f"Historico: {len(serie):,} horas | "
        f"{serie.index.min()} a {serie.index.max()}"
    )

    return serie


def construir_features(serie, horizonte):
    """
    Construye las mismas variables del Ridge diario,
    pero con retardos seguros para el horizonte.

    Horizonte 1: retardo minimo 48 horas.
    Horizonte 2: retardo minimo 72 horas.
    ...
    Horizonte 7: retardo minimo 192 horas.

    La emision se simula a las 00:00 UTC del dia
    anterior al inicio del periodo pronosticado.
    """

    indice = serie.index
    local = indice.tz_convert("Europe/Madrid")

    X = pd.DataFrame(index=indice)

    X["hora"] = local.hour
    X["dia_semana"] = local.dayofweek
    X["mes"] = local.month
    X["fin_semana"] = (
        local.dayofweek >= 5
    ).astype(int)

    X["hora_sin"] = np.sin(
        2 * np.pi * local.hour / 24
    )
    X["hora_cos"] = np.cos(
        2 * np.pi * local.hour / 24
    )

    X["semana_sin"] = np.sin(
        2 * np.pi * local.dayofweek / 7
    )
    X["semana_cos"] = np.cos(
        2 * np.pi * local.dayofweek / 7
    )

    X["mes_sin"] = np.sin(
        2 * np.pi * (local.month - 1) / 12
    )
    X["mes_cos"] = np.cos(
        2 * np.pi * (local.month - 1) / 12
    )

    # Para el dia 1 coincide con el Ridge diario.
    # Para los demas aumenta el retardo minimo.
    desplazamiento = 24 * (horizonte + 1)

    lags = (0, 24, 120, 288)

    for nombre, adicional in zip(
        (48, 72, 168, 336),
        lags,
    ):
        X[f"precio_lag_{nombre}h"] = (
            serie.shift(desplazamiento + adicional)
        )

    historico = serie.shift(desplazamiento)

    for ventana in (24, 168):
        X[f"precio_media_{ventana}h"] = (
            historico
            .rolling(
                window=ventana,
                min_periods=ventana,
            )
            .mean()
        )

        X[f"precio_std_{ventana}h"] = (
            historico
            .rolling(
                window=ventana,
                min_periods=ventana,
            )
            .std()
        )

    X["precio_spot"] = serie
    X["baseline"] = serie.shift(desplazamiento)

    return X


def preparar_datos_entrenamiento(serie, horizonte):
    datos = construir_features(serie, horizonte)

    datos = datos.dropna(
        subset=FEATURES + ["precio_spot", "baseline"]
    ).copy()

    # Usar solamente dias UTC completos.
    dia = datos.index.normalize()

    cantidad = datos.groupby(dia)[
        "precio_spot"
    ].transform("size")

    datos = datos.loc[cantidad == 24].copy()

    if datos.empty:
        raise RuntimeError(
            f"No hay datos para horizonte {horizonte}."
        )

    return datos


def crear_cortes(serie):
    """
    Usa el ultimo dia COMPLETO como referencia.

    Test: ultimos 365 dias.
    Validacion: 365 dias anteriores.
    Se dejan 7 dias de separacion entre conjuntos.
    """

    ultima_hora = serie.index.max()

    ultimo_dia = ultima_hora.normalize()

    if ultima_hora.hour != 23:
        ultimo_dia -= pd.Timedelta(days=1)

    inicio_test = (
        ultimo_dia - pd.Timedelta(days=364)
    )

    inicio_val = (
        inicio_test
        - pd.Timedelta(
            days=DIAS_VALIDACION + DIAS_SEPARACION
        )
    )

    return inicio_val, inicio_test, ultimo_dia


def separar(datos, cortes):
    inicio_val, inicio_test, ultimo_dia = cortes

    dias = datos.index.normalize()

    fin_train = (
        inicio_val - pd.Timedelta(days=DIAS_SEPARACION)
    )

    fin_val = (
        inicio_test - pd.Timedelta(days=DIAS_SEPARACION)
    )

    train = datos.loc[dias < fin_train]
    val = datos.loc[
        (dias >= inicio_val) & (dias < fin_val)
    ]
    test = datos.loc[
        (dias >= inicio_test) & (dias <= ultimo_dia)
    ]

    if min(len(train), len(val), len(test)) == 0:
        raise RuntimeError(
            "No hay datos suficientes para train/val/test."
        )

    return train, val, test


def crear_modelo():
    return Pipeline([
        ("scaler", StandardScaler()),
        ("regressor", Ridge(alpha=ALPHA_RIDGE)),
    ])


def calcular_metricas(y, pred):
    return {
        "mae": round(
            float(mean_absolute_error(y, pred)), 4
        ),
        "rmse": round(
            float(np.sqrt(mean_squared_error(y, pred))), 4
        ),
        "r2": round(
            float(r2_score(y, pred)), 4
        ),
    }


def entrenar():
    print("\n=== GRIDMIND AI - MODELOS SEMANALES ===")

    serie = cargar_serie()
    cortes = crear_cortes(serie)

    CARPETA_MODELOS.mkdir(
        parents=True,
        exist_ok=True,
    )

    CARPETA_REPORTES.mkdir(
        parents=True,
        exist_ok=True,
    )

    resultados = []

    for horizonte in HORIZONTES:
        print(
            f"\n{'=' * 50}\n"
            f"ENTRENANDO DIA +{horizonte}\n"
            f"{'=' * 50}"
        )

        datos = preparar_datos_entrenamiento(
            serie,
            horizonte,
        )

        train, val, test = separar(datos, cortes)

        modelo = crear_modelo()

        modelo.fit(
            train[FEATURES],
            train["precio_spot"],
        )

        pred_val = modelo.predict(val[FEATURES])
        pred_test = modelo.predict(test[FEATURES])

        metricas_val = calcular_metricas(
            val["precio_spot"],
            pred_val,
        )

        metricas_test = calcular_metricas(
            test["precio_spot"],
            pred_test,
        )

        baseline_val = calcular_metricas(
            val["precio_spot"],
            val["baseline"],
        )

        baseline_test = calcular_metricas(
            test["precio_spot"],
            test["baseline"],
        )

        # La evaluacion se calcula antes del
        # reentrenamiento final.
        #
        # Tras evaluar, entrenamos un modelo
        # para inferencia utilizando todo el historico.
        modelo_final = crear_modelo()

        modelo_final.fit(
            datos[FEATURES],
            datos["precio_spot"],
        )

        ruta = (
            CARPETA_MODELOS
            / f"ridge_dia_{horizonte}.joblib"
        )

        joblib.dump(
            {
                "modelo": modelo_final,
                "horizonte_dias": horizonte,
                "features": FEATURES,
                "desplazamiento_minimo_horas": (
                    24 * (horizonte + 1)
                ),
                "tipo": "modelo_semanal_experimental",
                "nota": (
                    "Modelo de inferencia reentrenado con "
                    "todo el historico tras evaluar."
                ),
            },
            ruta,
        )

        fila = {
            "horizonte": horizonte,
            "train_filas": len(train),
            "validation_filas": len(val),
            "test_filas": len(test),
            "mae_val": metricas_val["mae"],
            "mae_baseline_val": baseline_val["mae"],
            "mae_test": metricas_test["mae"],
            "mae_baseline_test": baseline_test["mae"],
            "rmse_test": metricas_test["rmse"],
            "r2_test": metricas_test["r2"],
        }

        resultados.append(fila)

        print(
            f"Train: {len(train):,} | "
            f"Val: {len(val):,} | "
            f"Test: {len(test):,}"
        )

        print(
            f"MAE validacion: {fila['mae_val']:.2f}"
            f" | Baseline: {fila['mae_baseline_val']:.2f}"
        )

        print(
            f"MAE test: {fila['mae_test']:.2f}"
            f" | Baseline: {fila['mae_baseline_test']:.2f}"
        )

        print(f"Modelo guardado: {ruta.name}")

    tabla = pd.DataFrame(resultados)

    tabla.to_csv(
        CARPETA_REPORTES / "metricas_semanales.csv",
        index=False,
        encoding="utf-8-sig",
    )

    resumen = {
        "proyecto": "GridMind AI",
        "tipo": "prediccion_semanal",
        "horizontes": 7,
        "modelo": "Ridge",
        "fecha_generacion_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "validacion": (
            "Division cronologica con separacion "
            "de siete dias entre conjuntos."
        ),
        "nota": (
            "Metricas calculadas con modelos "
            "entrenados solo en train. "
            "Los artefactos finales se reentrenan "
            "con todo el historico despues de evaluar."
        ),
        "resultados": resultados,
    }

    with (
        CARPETA_REPORTES / "experimento_semanal.json"
    ).open("w", encoding="utf-8") as f:
        json.dump(
            resumen,
            f,
            ensure_ascii=False,
            indent=2,
        )

    print("\n=== COMPARACION SEMANAL ===")
    print(
        tabla[
            [
                "horizonte",
                "mae_val",
                "mae_baseline_val",
                "mae_test",
                "mae_baseline_test",
            ]
        ].to_string(index=False)
    )

    print("\nExperimento semanal completado.")


def predecir_semana():
    print("\n=== GRIDMIND AI - PREDICCION 7 DIAS ===")

    hoy_utc = datetime.now(timezone.utc).date()
    inicio = hoy_utc + timedelta(days=1)

    fecha_emision = pd.Timestamp(
        hoy_utc,
        tz="UTC",
    )

    fin = (
        pd.Timestamp(inicio, tz="UTC")
        + pd.Timedelta(days=7)
        - pd.Timedelta(hours=1)
    )

    serie = cargar_serie()

    if serie.index.max() >= fecha_emision:
        # Retirar datos posteriores al momento
        # simulado de emision.
        serie = serie.loc[
            serie.index < fecha_emision
        ]

    indice = pd.date_range(
        start=serie.index.min(),
        end=fin,
        freq="h",
        tz="UTC",
    )

    serie = serie.reindex(indice)

    predicciones = []

    for horizonte in HORIZONTES:
        ruta = (
            CARPETA_MODELOS
            / f"ridge_dia_{horizonte}.joblib"
        )

        if not ruta.exists():
            raise RuntimeError(
                f"Falta {ruta.name}. Ejecuta --entrenar."
            )

        artefacto = joblib.load(ruta)

        if artefacto["horizonte_dias"] != horizonte:
            raise RuntimeError(
                "El horizonte del modelo no coincide."
            )

        if list(artefacto["features"]) != FEATURES:
            raise RuntimeError(
                "Las variables del modelo no coinciden."
            )

        inicio_dia = (
            pd.Timestamp(inicio, tz="UTC")
            + pd.Timedelta(days=horizonte - 1)
        )

        fin_dia = (
            inicio_dia + pd.Timedelta(hours=23)
        )

        # Para evitar fuga temporal, la ultima
        # observacion historica referenciada debe
        # ser anterior a fecha_emision.
        retraso = 24 * (horizonte + 1)

        ultima_referencia = (
            fin_dia - pd.Timedelta(hours=retraso)
        )

        if ultima_referencia >= fecha_emision:
            raise RuntimeError(
                "Riesgo de data leakage detectado."
            )

        datos = construir_features(
            serie,
            horizonte,
        )

        X = datos.loc[
            inicio_dia:fin_dia,
            FEATURES,
        ]

        if len(X) != 24:
            raise RuntimeError(
                f"Dia +{horizonte}: no hay 24 horas."
            )

        if X.isna().any().any():
            raise RuntimeError(
                f"Dia +{horizonte}: faltan precios "
                "historicos. Actualiza el pipeline."
            )

        valores = artefacto["modelo"].predict(X)

        if not np.isfinite(valores).all():
            raise RuntimeError(
                "El modelo genero valores no finitos."
            )

        for fecha, precio in zip(X.index, valores):
            predicciones.append({
                "fecha_hora_utc": fecha.isoformat(),
                "dia_horizonte": horizonte,
                "precio_estimado_eur_mwh": round(
                    float(precio),
                    4,
                ),
            })

        print(
            f"Dia +{horizonte}: 24 precios | "
            f"Media {np.mean(valores):.2f} EUR/MWh"
        )

    if len(predicciones) != 168:
        raise RuntimeError(
            "La prediccion semanal no tiene 168 horas."
        )

    CARPETA_PREDICCIONES.mkdir(
        parents=True,
        exist_ok=True,
    )

    salida = {
        "proyecto": "GridMind AI",
        "modelo": "Ridge multihorizonte (7 modelos)",
        "estado": "experimental",
        "fecha_emision_simulada_utc": (
            fecha_emision.isoformat()
        ),
        "primer_dia_utc": inicio.isoformat(),
        "ultimo_dia_utc": (
            inicio + timedelta(days=6)
        ).isoformat(),
        "horizonte_dias": 7,
        "total_predicciones": 168,
        "unidad": "EUR/MWh",
        "advertencia": (
            "Prediccion experimental. "
            "La precision varia por horizonte y "
            "la disponibilidad real de publicacion "
            "no esta completamente verificada."
        ),
        "predicciones": predicciones,
    }

    archivo = (
        CARPETA_PREDICCIONES
        / f"prediccion_semanal_{inicio.isoformat()}.json"
    )

    with archivo.open("w", encoding="utf-8") as f:
        json.dump(
            salida,
            f,
            ensure_ascii=False,
            indent=2,
        )

    print("\n168 predicciones generadas.")
    print(f"JSON: {archivo}")

    try:
        limpiar_predicciones(aplicar=True)
    except OSError as exc:
        print(
            "\nAVISO: No se pudo completar "
            f"la limpieza automática: {exc}"
        )

    return salida


def main():
    parser = argparse.ArgumentParser()

    grupo = parser.add_mutually_exclusive_group(
        required=True
    )

    grupo.add_argument(
        "--entrenar",
        action="store_true",
    )

    grupo.add_argument(
        "--predecir",
        action="store_true",
    )

    args = parser.parse_args()

    if args.entrenar:
        entrenar()
    else:
        predecir_semana()


if __name__ == "__main__":
    main()
