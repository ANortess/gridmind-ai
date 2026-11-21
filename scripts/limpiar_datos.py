
#!/usr/bin/env python3
"""
GridMind AI - Limpieza definitiva de indicadores e-sios.

Bronze -> Silver

- Procesa los 12 indicadores.
- Conserva la frecuencia original de cada serie.
- Valida fechas, valores y zonas.
- Elimina duplicados identicos.
- Excluye y documenta valores contradictorios.
- Detecta archivos mensuales ausentes.
- Mantiene la trazabilidad de archivos originales.
- No modifica ningun archivo Bronze.

Uso:
    python scripts/limpiar_datos.py
"""

import argparse
import csv
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURACION
# ============================================================

PROYECTO = Path(__file__).resolve().parent.parent

RAW = (
    PROYECTO
    / "data"
    / "raw"
    / "CSVs_historico_mensual"
)

SILVER = (
    PROYECTO
    / "data"
    / "processed"
    / "silver"
)

REPORTS = (
    PROYECTO
    / "data"
    / "processed"
    / "reports"
)

IDS = [
    600, 544, 1293, 542, 14, 12,
    9, 4, 1, 25, 10037, 10043
]

REQUERIDAS = {
    "indicator_id",
    "datetime_utc",
    "value",
    "geo_id",
}

COLUMNAS_SILVER = [
    "indicator_id",
    "datetime_utc",
    "value",
    "geo_id",
    "geo_name",
    "source_file",
]

COLUMNAS_CONFLICTOS = [
    "indicator_id",
    "datetime_utc",
    "geo_id",
    "value",
    "source_file",
]

COLUMNAS_RESUMEN = [
    "indicator_id",
    "mes_utc",
    "csv_origen_mes_existe",
    "filas_periodo",
    "duplicados_identicos",
    "instantes_con_conflicto",
    "filas_conflictivas",
    "filas_silver",
    "zonas",
]

COLUMNAS_AUDITORIA = [
    "indicator_id",
    "archivo",
    "filas_leidas",
    "filas_invalidas",
    "filas_otro_indicador",
    "filas_validas",
]


# ============================================================
# ESCRITURA ATOMICA
# ============================================================

def guardar_csv(df, ruta):
    ruta.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporal = ruta.with_suffix(".tmp")

    try:
        df.to_csv(
            temporal,
            index=False,
            encoding="utf-8-sig",
        )

        os.replace(temporal, ruta)

    finally:
        temporal.unlink(missing_ok=True)


# ============================================================
# MESES
# ============================================================

def obtener_meses(carpeta):
    archivos = sorted(
        carpeta.glob("????-??.csv")
    )

    periodos = []

    for archivo in archivos:
        try:
            periodo = pd.Period(
                archivo.stem,
                freq="M",
            )
            periodos.append(periodo)

        except ValueError:
            print(
                f"AVISO: nombre no mensual: {archivo.name}"
            )

    if not periodos:
        return []

    # Incluye meses sin archivo entre el primero y el ultimo.
    return list(
        pd.period_range(
            start=min(periodos),
            end=max(periodos),
            freq="M",
        )
    )


# ============================================================
# LECTURA Y VALIDACION DEL BRONZE
# ============================================================

def crear_lector(indicador, auditoria):

    carpeta = RAW / f"indicador_{indicador}"

    @lru_cache(maxsize=3)
    def leer_mes(etiqueta):

        archivo = carpeta / f"{etiqueta}.csv"

        if not archivo.exists():
            return pd.DataFrame(
                columns=[
                    "indicator_id",
                    "datetime_utc",
                    "value",
                    "geo_id",
                    "geo_name",
                    "source_file",
                ]
            )

        try:
            df = pd.read_csv(
                archivo,
                encoding="utf-8-sig",
                low_memory=False,
            )

        except (OSError, pd.errors.ParserError) as exc:
            raise RuntimeError(
                f"No se puede leer {archivo}: {exc}"
            ) from exc

        if not REQUERIDAS.issubset(df.columns):
            raise ValueError(
                f"Faltan columnas obligatorias en {archivo}"
            )

        filas_leidas = len(df)

        if "geo_name" not in df.columns:
            df["geo_name"] = ""

        df = df[
            [
                "indicator_id",
                "datetime_utc",
                "value",
                "geo_id",
                "geo_name",
            ]
        ].copy()

        # Convertir los tipos.
        df["indicator_id"] = pd.to_numeric(
            df["indicator_id"],
            errors="coerce",
        )

        df["datetime_utc"] = pd.to_datetime(
            df["datetime_utc"],
            utc=True,
            errors="coerce",
        )

        df["value"] = pd.to_numeric(
            df["value"],
            errors="coerce",
        )

        df["geo_id"] = pd.to_numeric(
            df["geo_id"],
            errors="coerce",
        )

        # No aceptamos identificadores geograficos
        # fraccionarios ni valores infinitos.
        geo_valida = (
            df["geo_id"].notna()
            & np.isfinite(df["geo_id"])
            & df["geo_id"].mod(1).eq(0)
        )

        valor_valido = (
            df["value"].notna()
            & np.isfinite(df["value"])
        )

        fecha_valida = df["datetime_utc"].notna()

        indicador_correcto = (
            df["indicator_id"] == indicador
        )

        validas = (
            geo_valida
            & valor_valido
            & fecha_valida
            & indicador_correcto
        )

        otro_indicador = int(
            (~indicador_correcto).sum()
        )

        invalidas = int(
            (~validas).sum()
        )

        auditoria.append({
            "indicator_id": indicador,
            "archivo": archivo.name,
            "filas_leidas": filas_leidas,
            "filas_invalidas": invalidas,
            "filas_otro_indicador": otro_indicador,
            "filas_validas": int(validas.sum()),
        })

        df = df.loc[validas].copy()

        df["indicator_id"] = indicador

        df["geo_id"] = (
            df["geo_id"]
            .astype("int64")
        )

        df["geo_name"] = (
            df["geo_name"]
            .fillna("")
            .astype(str)
        )

        df["source_file"] = str(
            archivo.relative_to(PROYECTO)
        ).replace("\\", "/")

        return df

    return leer_mes


# ============================================================
# LIMPIAR UN MES UTC
# ============================================================

def limpiar_mes(
    indicador,
    periodo,
    leer_mes,
    conflictos_writer,
):

    # Una consulta mensual local puede incluir
    # registros de otro mes UTC.
    #
    # Por eso comprobamos el mes anterior,
    # el actual y el posterior.
    etiquetas = [
        str(periodo - 1),
        str(periodo),
        str(periodo + 1),
    ]

    fragmentos = []

    for etiqueta in etiquetas:
        df = leer_mes(etiqueta)

        if not df.empty:
            fragmentos.append(df)

    carpeta = RAW / f"indicador_{indicador}"

    existe_mes = (
        carpeta / f"{periodo}.csv"
    ).exists()

    ruta_silver = (
        SILVER
        / f"indicador_{indicador}"
        / f"{periodo}.csv"
    )

    if not fragmentos:

        ruta_silver.unlink(missing_ok=True)

        return {
            "indicator_id": indicador,
            "mes_utc": str(periodo),
            "csv_origen_mes_existe": existe_mes,
            "filas_periodo": 0,
            "duplicados_identicos": 0,
            "instantes_con_conflicto": 0,
            "filas_conflictivas": 0,
            "filas_silver": 0,
            "zonas": 0,
        }

    df = pd.concat(
        fragmentos,
        ignore_index=True,
    )

    # Quedarnos con el mes UTC real.
    df = df.loc[
        df["datetime_utc"].dt.strftime("%Y-%m")
        == str(periodo)
    ].copy()

    filas_periodo = len(df)

    if df.empty:

        ruta_silver.unlink(missing_ok=True)

        return {
            "indicator_id": indicador,
            "mes_utc": str(periodo),
            "csv_origen_mes_existe": existe_mes,
            "filas_periodo": 0,
            "duplicados_identicos": 0,
            "instantes_con_conflicto": 0,
            "filas_conflictivas": 0,
            "filas_silver": 0,
            "zonas": 0,
        }

    # --------------------------------------------------------
    # Duplicados identicos
    # --------------------------------------------------------

    claves = [
        "datetime_utc",
        "geo_id",
    ]

    duplicados = df.duplicated(
        subset=claves + ["value"],
        keep="first",
    )

    cantidad_identicos = int(
        duplicados.sum()
    )

    df = df.loc[
        ~duplicados
    ].copy()

    # --------------------------------------------------------
    # Contradicciones:
    # misma fecha UTC + zona con valores distintos
    # --------------------------------------------------------

    cantidades = (
        df.groupby(claves)["value"]
        .nunique()
    )

    claves_conflictivas = (
        cantidades[cantidades > 1]
        .reset_index()[claves]
    )

    numero_instantes_conflictivos = len(
        claves_conflictivas
    )

    df = df.merge(
        claves_conflictivas.assign(
            _conflicto=True
        ),
        on=claves,
        how="left",
    )

    en_conflicto = (
        df["_conflicto"]
        .fillna(False)
        .astype(bool)
    )

    conflictos = df.loc[
        en_conflicto
    ].copy()

    if not conflictos.empty:

        for fila in conflictos[
            COLUMNAS_CONFLICTOS
        ].itertuples(
            index=False,
            name=None,
        ):

            fila = list(fila)

            # Convertir datetime a texto UTC.
            fila[1] = fila[1].isoformat()

            conflictos_writer.writerow(fila)

    numero_filas_conflictivas = len(
        conflictos
    )

    limpio = df.loc[
        ~en_conflicto
    ].copy()

    limpio = limpio.drop(
        columns=["_conflicto"]
    )

    limpio = limpio[
        COLUMNAS_SILVER
    ].copy()

    limpio = limpio.sort_values(
        ["datetime_utc", "geo_id"]
    )

    numero_zonas = int(
        limpio["geo_id"].nunique()
    )

    # --------------------------------------------------------
    # Guardar Silver
    # --------------------------------------------------------

    if limpio.empty:
        ruta_silver.unlink(missing_ok=True)

    else:
        guardar_csv(
            limpio,
            ruta_silver,
        )

    return {
        "indicator_id": indicador,
        "mes_utc": str(periodo),
        "csv_origen_mes_existe": existe_mes,
        "filas_periodo": filas_periodo,
        "duplicados_identicos": cantidad_identicos,
        "instantes_con_conflicto": (
            numero_instantes_conflictivos
        ),
        "filas_conflictivas": (
            numero_filas_conflictivas
        ),
        "filas_silver": len(limpio),
        "zonas": numero_zonas,
    }


# ============================================================
# EJECUCION
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Limpieza Bronze -> Silver "
            "de los 12 indicadores e-sios"
        )
    )

    parser.add_argument(
        "--ids",
        nargs="+",
        type=int,
        default=IDS,
        help="Indicadores que quieres limpiar",
    )

    args = parser.parse_args()

    if not RAW.is_dir():
        parser.error(
            f"No existe la carpeta: {RAW}"
        )

    SILVER.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    resumen = []
    auditoria = []

    ruta_conflictos = (
        REPORTS / "conflictos_limpieza.csv"
    )

    # Se reconstruye el informe de conflictos
    # de esta ejecucion.
    with ruta_conflictos.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as archivo_conflictos:

        writer = csv.writer(
            archivo_conflictos
        )

        writer.writerow(
            COLUMNAS_CONFLICTOS
        )

        for indicador in args.ids:

            carpeta = (
                RAW / f"indicador_{indicador}"
            )

            print(
                f"\nIndicador {indicador}",
                flush=True,
            )

            if not carpeta.exists():
                print(
                    "  AVISO: carpeta inexistente"
                )
                continue

            meses = obtener_meses(
                carpeta
            )

            if not meses:
                print(
                    "  AVISO: no hay CSV mensuales"
                )
                continue

            leer_mes = crear_lector(
                indicador,
                auditoria,
            )

            for periodo in meses:

                resultado = limpiar_mes(
                    indicador,
                    periodo,
                    leer_mes,
                    writer,
                )

                resumen.append(
                    resultado
                )

                print(
                    f"  {periodo}: "
                    f"{resultado['filas_silver']:,} filas "
                    f"Silver | "
                    f"{resultado['duplicados_identicos']} "
                    f"duplicados | "
                    f"{resultado['instantes_con_conflicto']} "
                    f"conflictos",
                    flush=True,
                )

            leer_mes.cache_clear()

    # --------------------------------------------------------
    # Guardar informes
    # --------------------------------------------------------

    resumen_df = pd.DataFrame(
        resumen,
        columns=COLUMNAS_RESUMEN,
    )

    guardar_csv(
        resumen_df,
        REPORTS / "informe_limpieza.csv",
    )

    auditoria_df = pd.DataFrame(
        auditoria,
        columns=COLUMNAS_AUDITORIA,
    )

    auditoria_df = auditoria_df.drop_duplicates(
        subset=["indicator_id", "archivo"]
    )

    guardar_csv(
        auditoria_df,
        REPORTS / "auditoria_archivos_limpieza.csv",
    )

    faltantes = resumen_df.loc[
        ~resumen_df[
            "csv_origen_mes_existe"
        ].astype(bool)
    ].copy()

    guardar_csv(
        faltantes,
        REPORTS / "meses_faltantes.csv",
    )

    print(
        "\n=== LIMPIEZA FINALIZADA ==="
    )

    print(
        "Filas Silver generadas:",
        int(
            resumen_df[
                "filas_silver"
            ].sum()
        ),
    )

    print(
        "Duplicados identicos:",
        int(
            resumen_df[
                "duplicados_identicos"
            ].sum()
        ),
    )

    print(
        "Instantes contradictorios:",
        int(
            resumen_df[
                "instantes_con_conflicto"
            ].sum()
        ),
    )

    print(
        "Meses sin CSV de origen:",
        len(faltantes),
    )

    print(
        "\nDatos preparados en:",
        SILVER,
    )

    print(
        "Informes guardados en:",
        REPORTS,
    )

    print(
        "\nNOTA: Silver conserva las frecuencias "
        "originales. La construccion del dataset "
        "Gold para Machine Learning se hara "
        "en el siguiente paso."
    )


if __name__ == "__main__":
    main()
