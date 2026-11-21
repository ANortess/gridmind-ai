
#!/usr/bin/env python3
"""GridMind AI: construcción del Gold horario para Machine Learning."""

import json
import os
import time
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "data" / "processed" / "gold"
CSV_SALIDA = GOLD_DIR / "dataset_gold_ml.csv"
INFORME_SALIDA = GOLD_DIR / "informe_gold_ml.json"

INDICADOR_PRECIO = 600
GEO_ESPANA = 3
LAGS = [48, 72, 168, 336]
VENTANAS = [24, 168]

load_dotenv(ROOT / ".env")


def conectar():
    """Conectar a PostgreSQL utilizando las variables de entorno."""
    password = os.getenv("PGPASSWORD")
    if password is None:
        password = getpass("Contraseña de PostgreSQL: ")

    return psycopg.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "5432"),
        dbname=os.getenv("PGDATABASE", "gridmind_ai"),
        user=os.getenv("PGUSER", "postgres"),
        password=password,
        connect_timeout=15
    )


def cargar_precios():
    """Recuperar exclusivamente el precio SPOT de España."""
    sql = """
        SELECT fecha_utc, valor AS precio_spot
        FROM mediciones
        WHERE indicator_id = %s AND geo_id = %s
        ORDER BY fecha_utc
    """

    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (INDICADOR_PRECIO, GEO_ESPANA))
            filas = cur.fetchall()

    if not filas:
        raise RuntimeError("No se encontraron precios del indicador 600, geo_id 3.")

    df = pd.DataFrame(filas, columns=["fecha_utc", "precio_spot"])
    df["fecha_utc"] = pd.to_datetime(df["fecha_utc"], utc=True)
    df["precio_spot"] = pd.to_numeric(df["precio_spot"], errors="coerce")

    if df["fecha_utc"].duplicated().any():
        raise RuntimeError("Existen instantes duplicados en el precio español.")

    if not np.isfinite(df["precio_spot"]).all():
        raise RuntimeError("Existen precios nulos o no finitos.")

    print(f"Mediciones originales: {len(df):,}")
    return df


def homogeneizar_precios(precios):
    """Convertir precios horarios y cuartohorarios a resolución horaria."""
    datos = precios.copy()
    datos["hora_utc"] = datos["fecha_utc"].dt.floor("h")
    datos["minuto"] = datos["fecha_utc"].dt.minute

    resumen = datos.groupby("hora_utc").agg(
        precio_spot=("precio_spot", "mean"),
        minutos=("minuto", lambda x: tuple(sorted(x))),
        mediciones=("precio_spot", "size")
    )

    patrones_validos = {(0,), (0, 15, 30, 45)}
    validas = resumen["minutos"].isin(patrones_validos)
    rechazadas = int((~validas).sum())

    if rechazadas:
        raise RuntimeError(
            f"Hay {rechazadas} horas con frecuencias irregulares. "
            "Revisa Silver antes de construir Gold."
        )

    df = resumen[["precio_spot"]].sort_index().asfreq("h")
    faltantes = int(df["precio_spot"].isna().sum())

    if faltantes:
        raise RuntimeError(
            f"Faltan {faltantes} horas en el precio. "
            "No se imputarán automáticamente."
        )

    print(f"Horas homogeneizadas: {len(df):,}")
    print(f"Horas rechazadas: {rechazadas}")
    print(f"Horas sin precio: {faltantes}")

    return df


def crear_features(df):
    """Generar variables seguras para una predicción diaria."""
    gold = df.copy()
    local = gold.index.tz_convert("Europe/Madrid")

    # Variables conocidas para cualquier fecha futura.
    gold["hora"] = local.hour
    gold["dia_semana"] = local.dayofweek
    gold["mes"] = local.month
    gold["fin_semana"] = (local.dayofweek >= 5).astype(int)

    # Codificación cíclica del calendario.
    gold["hora_sin"] = np.sin(2 * np.pi * local.hour / 24)
    gold["hora_cos"] = np.cos(2 * np.pi * local.hour / 24)
    gold["semana_sin"] = np.sin(2 * np.pi * local.dayofweek / 7)
    gold["semana_cos"] = np.cos(2 * np.pi * local.dayofweek / 7)
    gold["mes_sin"] = np.sin(2 * np.pi * (local.month - 1) / 12)
    gold["mes_cos"] = np.cos(2 * np.pi * (local.month - 1) / 12)

    # Retardos: nunca utilizan precios del día objetivo ni del anterior.
    for lag in LAGS:
        gold[f"precio_lag_{lag}h"] = gold["precio_spot"].shift(lag)

    # Estadísticas históricas calculadas solo con precios anteriores.
    for ventana in VENTANAS:
        historico = gold["precio_spot"].shift(48)
        gold[f"precio_media_{ventana}h"] = historico.rolling(
            window=ventana, min_periods=ventana
        ).mean()
        gold[f"precio_std_{ventana}h"] = historico.rolling(
            window=ventana, min_periods=ventana
        ).std()

    # Definimos un día objetivo UTC y la emisión a las 00:00 UTC del día anterior.
    gold["fecha_emision_utc"] = (
        gold.index.normalize() - pd.Timedelta(days=1)
    )
    gold["fecha_objetivo_utc"] = gold.index

    # Eliminar únicamente el periodo inicial sin histórico suficiente.
    iniciales = len(gold)
    gold = gold.dropna().copy()
    descartadas_lags = iniciales - len(gold)

    # Entrenamos con días completos: 24 precios horarios por día UTC.
    dia_objetivo = gold.index.normalize()
    conteo_dias = gold.groupby(dia_objetivo)["precio_spot"].transform("size")
    dias_incompletos = int((conteo_dias != 24).sum())
    gold = gold.loc[conteo_dias == 24].copy()

    if gold.empty:
        raise RuntimeError("No quedan días completos con features válidas.")

    # Garantizar que todas las características históricas sean anteriores
    # al instante de emisión de la predicción.
    for lag in LAGS:
        instante_historico = gold.index - pd.Timedelta(hours=lag)
        if not (instante_historico < gold["fecha_emision_utc"]).all():
            raise RuntimeError(f"El lag {lag}h provoca data leakage.")

    print(f"Filas iniciales sin lags completos: {descartadas_lags:,}")
    print(f"Filas descartadas por días incompletos: {dias_incompletos:,}")
    print(f"Registros Gold válidos: {len(gold):,}")

    return gold


def separar_temporalmente(gold):
    """Reservar los últimos 12 meses para test y los 12 previos para validación."""
    ultimo_dia = gold.index.max().normalize()
    primer_dia_test = ultimo_dia - pd.DateOffset(months=12) + pd.Timedelta(days=1)
    primer_dia_val = primer_dia_test - pd.DateOffset(months=12)

    gold["split"] = "train"
    gold.loc[gold.index >= primer_dia_val, "split"] = "validation"
    gold.loc[gold.index >= primer_dia_test, "split"] = "test"

    cantidades = gold["split"].value_counts()
    if not {"train", "validation", "test"}.issubset(set(cantidades.index)):
        raise RuntimeError("No hay datos suficientes para los tres conjuntos.")

    print("\n=== DIVISIÓN TEMPORAL ===")
    for nombre in ["train", "validation", "test"]:
        parte = gold[gold["split"] == nombre]
        print(
            f"{nombre}: {len(parte):,} filas | "
            f"{parte.index.min():%Y-%m-%d} a "
            f"{parte.index.max():%Y-%m-%d}"
        )

    return gold


def guardar(gold):
    """Exportar el Gold y guardar un resumen reproducible."""
    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    columnas = [
        "fecha_objetivo_utc", "fecha_emision_utc", "precio_spot",
        "hora", "dia_semana", "mes", "fin_semana",
        "hora_sin", "hora_cos", "semana_sin", "semana_cos",
        "mes_sin", "mes_cos",
        *[f"precio_lag_{lag}h" for lag in LAGS],
        *[f"precio_{metrica}_{v}h" for v in VENTANAS
          for metrica in ("media", "std")],
        "split"
    ]

    gold = gold[columnas].sort_index()
    gold.to_csv(CSV_SALIDA, index=False, encoding="utf-8")

    informe = {
        "proyecto": "GridMind AI",
        "fecha_generacion_utc": datetime.now(timezone.utc).isoformat(),
        "indicador_objetivo": INDICADOR_PRECIO,
        "geo_id": GEO_ESPANA,
        "resolucion": "horaria",
        "horizonte": "24 horas del siguiente día UTC",
        "filas": len(gold),
        "dias": len(gold) // 24,
        "primera_fecha": gold.index.min().isoformat(),
        "ultima_fecha": gold.index.max().isoformat(),
        "columnas": columnas,
        "splits": gold["split"].value_counts().to_dict(),
        "nulos": int(gold.isna().sum().sum()),
        "duplicados_fecha": int(gold.index.duplicated().sum()),
        "metodologia": (
            "Calendario y precios históricos con retardos mínimos "
            "de 48 horas. Emisión simulada a las 00:00 UTC del "
            "día anterior al día objetivo. Disponibilidad real "
            "de publicación pendiente de verificar."
        )
    }

    with INFORME_SALIDA.open("w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=2)

    print("\n=== GOLD GENERADO CORRECTAMENTE ===")
    print(f"CSV: {CSV_SALIDA}")
    print(f"Informe: {INFORME_SALIDA}")
    print(f"Filas: {len(gold):,}")
    print(f"Días completos: {len(gold) // 24:,}")
    print(f"Variables totales: {len(columnas)}")
    print(f"Valores nulos: {informe['nulos']}")
    print(f"Fechas duplicadas: {informe['duplicados_fecha']}")


def main():
    inicio = time.perf_counter()
    print("\n=== GRIDMIND AI - CONSTRUCCIÓN GOLD ML ===")

    precios = cargar_precios()
    horario = homogeneizar_precios(precios)
    gold = crear_features(horario)
    gold = separar_temporalmente(gold)
    guardar(gold)

    print(f"\nDuración: {time.perf_counter() - inicio:.2f} segundos")
    print("GOLD LISTO PARA MACHINE LEARNING")


if __name__ == "__main__":
    main()
