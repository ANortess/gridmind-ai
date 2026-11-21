
#!/usr/bin/env python3
"""
GridMind AI - Entrega 02
Pipeline reproducible: Bronze -> Silver -> Gold.

Mejoras:
- Frecuencias y unidades documentadas.
- Validacion de intervalos completos por hora.
- Duplicados identicos y contradictorios separados.
- Informes de huecos y cobertura temporal.
- Recuentos diferenciados de entrada y Silver.
- Muestras Bronze/Gold con trazabilidad.

No descarga datos.
No modifica los CSV originales.
No sobrescribe el documento del profesor.

Uso:
python scripts/preparar_entrega02.py --desde 2026-08-01 --hasta 2026-09-30
"""

import argparse
import json
from pathlib import Path

import pandas as pd


# ============================================================
# 1. RUTAS
# ============================================================

ROOT = Path(__file__).resolve().parents[3]

RAW = ROOT / "data" / "raw" / "CSVs_historico_mensual"
PROCESSED = ROOT / "data" / "processed"
SILVER = PROCESSED / "silver"
GOLD = PROCESSED / "gold"
SAMPLE = ROOT / "data" / "sample"

TIMEZONE = "Europe/Madrid"

COLUMNAS_REQUERIDAS = {
    "indicator_id",
    "datetime_utc",
    "value",
    "geo_id",
}


# ============================================================
# 2. CONFIGURACION DE INDICADORES
# ============================================================

# Frecuencias usadas en la demostracion de 2026.
# Para procesar otros periodos historicos hay que comprobar
# los cambios de granularidad en los metadatos oficiales.

CONFIG = {
    600: {
        "nombre": "precio_spot_espana",
        "geo_id": 3,
        "frecuencia_minutos": 15,
        "unidad": "EUR/MWh",
        "tipo": "precio",
        "agregacion": "media aritmetica temporal",
        "justificacion": (
            "Cuatro precios de intervalos de igual duracion "
            "se promedian para obtener un valor horario. "
            "Validar la equivalencia con la definicion oficial."
        ),
    },
    544: {
        "nombre": "demanda_prevista",
        "geo_id": 8741,
        "frecuencia_minutos": 5,
        "unidad": "MW",
        "tipo": "potencia",
        "agregacion": "media aritmetica temporal",
        "justificacion": (
            "La media de doce observaciones de potencia "
            "representa la potencia media de la hora. "
            "No se suman valores expresados en MW."
        ),
    },
    542: {
        "nombre": "solar_prevista",
        "geo_id": 8741,
        "frecuencia_minutos": 15,
        "unidad": "MW (pendiente de verificar)",
        "tipo": "potencia prevista",
        "agregacion": "media aritmetica temporal",
        "justificacion": (
            "Se calcula el promedio de cuatro valores "
            "de igual duracion. Verificar unidad, frecuencia "
            "y significado en los metadatos oficiales."
        ),
    },
}


# ============================================================
# 3. FUNCIONES AUXILIARES
# ============================================================

def guardar_csv(df, ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta, index=False, encoding="utf-8-sig")


def guardar_json(objeto, ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)

    ruta.write_text(
        json.dumps(
            objeto,
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )


def meses_entre(inicio_utc, fin_utc):
    """Devuelve los meses UTC necesarios para un intervalo."""
    ultimo = fin_utc - pd.Timedelta(nanoseconds=1)

    return pd.period_range(
        start=inicio_utc.tz_localize(None).to_period("M"),
        end=ultimo.tz_localize(None).to_period("M"),
        freq="M",
    )


def intervalo_horario(inicio_utc, fin_utc):
    """Indice de horas UTC solicitado, incluyendo horas sin datos."""
    return pd.date_range(
        start=inicio_utc,
        end=fin_utc,
        freq="1h",
        inclusive="left",
    )


# ============================================================
# 4. BRONZE: LECTURA DE CSV ORIGINALES
# ============================================================

def cargar_bronze(indicador, inicio_utc, fin_utc):
    carpeta = RAW / f"indicador_{indicador}"

    if not carpeta.exists():
        raise FileNotFoundError(
            f"No existe la carpeta: {carpeta}"
        )

    archivos = []
    fragmentos = []

    for mes in meses_entre(inicio_utc, fin_utc):
        archivo = carpeta / f"{mes}.csv"

        if not archivo.exists():
            archivos.append({
                "archivo": archivo.name,
                "estado": "faltante",
            })
            continue

        try:
            df = pd.read_csv(
                archivo,
                encoding="utf-8-sig",
                low_memory=False,
            )

        except (pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            archivos.append({
                "archivo": archivo.name,
                "estado": f"error_lectura: {exc}",
            })
            continue

        if not COLUMNAS_REQUERIDAS.issubset(df.columns):
            archivos.append({
                "archivo": archivo.name,
                "estado": "columnas_insuficientes",
            })
            continue

        df = df[
            ["indicator_id", "datetime_utc", "value", "geo_id"]
        ].copy()

        df["archivo_origen"] = (
            f"data/raw/CSVs_historico_mensual/"
            f"indicador_{indicador}/{archivo.name}"
        )

        fragmentos.append(df)

        archivos.append({
            "archivo": archivo.name,
            "estado": "leido",
            "filas": len(df),
        })

    if not fragmentos:
        raise ValueError(
            f"No hay CSV legibles para el indicador {indicador}"
        )

    bronze = pd.concat(
        fragmentos,
        ignore_index=True,
    )

    return bronze, archivos


# ============================================================
# 5. SILVER: LIMPIEZA Y VALIDACION
# ============================================================

def limpiar_indicador(
    indicador,
    inicio_utc,
    fin_utc,
):
    cfg = CONFIG[indicador]
    minutos = cfg["frecuencia_minutos"]
    esperados = 60 // minutos

    bronze, archivos = cargar_bronze(
        indicador,
        inicio_utc,
        fin_utc,
    )

    total_leidas = len(bronze)

    # Seleccion geografica
    bronze["geo_id"] = pd.to_numeric(
        bronze["geo_id"],
        errors="coerce",
    )

    bronze = bronze.loc[
        bronze["geo_id"] == cfg["geo_id"]
    ].copy()

    total_zona = len(bronze)

    # Conversion de tipos
    bronze["fecha_utc"] = pd.to_datetime(
        bronze["datetime_utc"],
        utc=True,
        errors="coerce",
    )

    bronze["valor"] = pd.to_numeric(
        bronze["value"],
        errors="coerce",
    )

    # Contar registros invalidos
    invalidos = bronze[
        bronze["fecha_utc"].isna()
        | bronze["valor"].isna()
    ].copy()

    bronze = bronze.dropna(
        subset=["fecha_utc", "valor"]
    ).copy()

    # Seleccionar el intervalo solicitado
    bronze = bronze.loc[
        (bronze["fecha_utc"] >= inicio_utc)
        & (bronze["fecha_utc"] < fin_utc)
    ].copy()

    # Mantener un subconjunto de columnas utiles
    bronze = bronze[
        ["fecha_utc", "valor", "archivo_origen"]
    ].sort_values("fecha_utc")

    filas_en_periodo = len(bronze)

    # --------------------------------------------------------
    # 5.1. Duplicados identicos
    # --------------------------------------------------------

    duplicados_exactos = bronze.duplicated(
        subset=["fecha_utc", "valor"],
        keep="first",
    )

    numero_duplicados_identicos = int(
        duplicados_exactos.sum()
    )

    sin_identicos = bronze.loc[
        ~duplicados_exactos
    ].copy()

    # --------------------------------------------------------
    # 5.2. Duplicados contradictorios
    # --------------------------------------------------------

    numero_valores = sin_identicos.groupby(
        "fecha_utc"
    )["valor"].nunique()

    fechas_conflictivas = numero_valores.loc[
        numero_valores > 1
    ].index

    conflictos = sin_identicos.loc[
        sin_identicos["fecha_utc"].isin(
            fechas_conflictivas
        )
    ].copy()

    conflictos["indicador_id"] = indicador

    # No elegimos arbitrariamente uno de los dos valores.
    # Excluimos ese instante y lo registramos.
    limpio = sin_identicos.loc[
        ~sin_identicos["fecha_utc"].isin(
            fechas_conflictivas
        )
    ].copy()

    numero_conflictos = len(fechas_conflictivas)

    # --------------------------------------------------------
    # 5.3. Validar alineacion temporal
    # --------------------------------------------------------

    # Ejemplo para frecuencia de 15 minutos:
    # 10:00, 10:15, 10:30, 10:45.
    #
    # No se aceptan timestamps fuera de esos intervalos.

    alineado = (
        limpio["fecha_utc"].dt.minute.mod(minutos).eq(0)
        & limpio["fecha_utc"].dt.second.eq(0)
        & limpio["fecha_utc"].dt.microsecond.eq(0)
        & limpio["fecha_utc"].dt.nanosecond.eq(0)
    )

    desalineados = int((~alineado).sum())

    limpio = limpio.loc[alineado].copy()

    # --------------------------------------------------------
    # 5.4. Agregacion horaria con cobertura estricta
    # --------------------------------------------------------

    limpio["hora_utc"] = limpio[
        "fecha_utc"
    ].dt.floor("1h")

    indice = intervalo_horario(
        inicio_utc,
        fin_utc,
    )

    # Agrupamos solo instantes validos y unicos.
    agregados = limpio.groupby("hora_utc").agg(
        valor_medio=("valor", "mean"),
        observaciones=("valor", "count"),
    )

    # Incluye tambien las horas que no tienen ningun dato.
    agregados = agregados.reindex(indice)

    agregados["observaciones"] = (
        agregados["observaciones"]
        .fillna(0)
        .astype(int)
    )

    agregados["esperadas"] = esperados

    # Una hora solo es completa si estan TODOS
    # los intervalos esperados.
    agregados["estado"] = "completa"

    agregados.loc[
        agregados["observaciones"] == 0,
        "estado",
    ] = "sin_datos"

    agregados.loc[
        (agregados["observaciones"] > 0)
        & (agregados["observaciones"] != esperados),
        "estado",
    ] = "parcial"

    # Al excluir valores conflictivos, esas horas
    # tambien quedaran parciales o ausentes.
    agregados.loc[
        agregados["estado"] != "completa",
        "valor_medio",
    ] = float("nan")

    # --------------------------------------------------------
    # 5.5. Crear informes de cobertura
    # --------------------------------------------------------

    cobertura = agregados.reset_index().rename(
        columns={"index": "fecha_utc"}
    )

    cobertura["indicador_id"] = indicador
    cobertura["unidad"] = cfg["unidad"]

    cobertura = cobertura[
        [
            "indicador_id",
            "fecha_utc",
            "observaciones",
            "esperadas",
            "estado",
            "valor_medio",
            "unidad",
        ]
    ]

    silver = cobertura.loc[
        cobertura["estado"] == "completa",
        ["fecha_utc", "valor_medio"],
    ].copy()

    silver = silver.rename(
        columns={
            "valor_medio": cfg["nombre"]
        }
    )

    # --------------------------------------------------------
    # 5.6. Estadisticas
    # --------------------------------------------------------

    estados = cobertura["estado"].value_counts()

    estadisticas = {
        "indicador": indicador,
        "nombre": cfg["nombre"],
        "geo_id": cfg["geo_id"],
        "unidad": cfg["unidad"],
        "tipo": cfg["tipo"],
        "frecuencia_minutos": minutos,
        "observaciones_esperadas_hora": esperados,
        "agregacion": cfg["agregacion"],
        "justificacion": cfg["justificacion"],
        "archivos": archivos,
        "archivos_leidos": sum(
            x["estado"] == "leido"
            for x in archivos
        ),
        "filas_bronze_leidas": total_leidas,
        "filas_zona_seleccionada": total_zona,
        "filas_invalidas": len(invalidos),
        "filas_zona_periodo": filas_en_periodo,
        "duplicados_identicos": numero_duplicados_identicos,
        "instantes_contradictorios": numero_conflictos,
        "filas_conflictivas": len(conflictos),
        "filas_desalineadas": desalineados,
        "filas_validas_antes_agregar": len(limpio),
        "horas_esperadas": len(indice),
        "horas_silver_validas": len(silver),
        "horas_parciales": int(
            estados.get("parcial", 0)
        ),
        "horas_sin_datos": int(
            estados.get("sin_datos", 0)
        ),
    }

    return {
        "bronze": bronze,
        "silver": silver,
        "cobertura": cobertura,
        "conflictos": conflictos,
        "estadisticas": estadisticas,
    }


# ============================================================
# 6. GOLD: DATASET PARA MACHINE LEARNING
# ============================================================

def crear_gold(
    resultado_precio,
    inicio_utc,
    fin_utc,
):
    silver = resultado_precio["silver"].copy()

    serie = (
        silver.set_index("fecha_utc")[
            "precio_spot_espana"
        ]
        .sort_index()
    )

    # Silver contiene tambien el historico adicional
    # necesario para calcular lags reales.

    indice = intervalo_horario(
        inicio_utc - pd.Timedelta(hours=168),
        fin_utc,
    )

    serie = serie.reindex(indice)

    gold = pd.DataFrame({
        "precio_spot": serie,
        "precio_lag_48h": serie.shift(48),
        "precio_lag_168h": serie.shift(168),
    })

    # Solo conservar las horas solicitadas.
    gold = gold.loc[
        (gold.index >= inicio_utc)
        & (gold.index < fin_utc)
    ].copy()

    local = gold.index.tz_convert(TIMEZONE)

    gold["hora_local"] = local.hour
    gold["dia_semana"] = local.dayofweek
    gold["mes"] = local.month

    gold["es_fin_semana"] = (
        local.dayofweek >= 5
    ).astype(int)

    antes_filtro = len(gold)

    gold = gold.dropna(
        subset=[
            "precio_spot",
            "precio_lag_48h",
            "precio_lag_168h",
        ]
    )

    gold.index.name = "fecha_utc"

    gold = gold.reset_index()

    return gold, {
        "horas_periodo_solicitado": antes_filtro,
        "filas_gold": len(gold),
        "horas_excluidas_por_objetivo_o_lags": (
            antes_filtro - len(gold)
        ),
    }


# ============================================================
# 7. TRAZABILIDAD DE MUESTRAS
# ============================================================

def crear_muestras(gold, resultado_precio):
    guardar_csv(
        gold.head(100),
        SAMPLE / "muestra_gridmind_gold.csv",
    )

    # Elegimos 5 filas Gold y sus tres instantes
    # de referencia: precio actual, -48h y -168h.

    muestra = gold.head(5).copy()

    registros_trazabilidad = []
    fechas_bronze = set()

    for _, fila in muestra.iterrows():
        fecha = fila["fecha_utc"]

        referencias = {
            "objetivo": fecha,
            "lag_48h": fecha - pd.Timedelta(hours=48),
            "lag_168h": fecha - pd.Timedelta(hours=168),
        }

        for funcion, fecha_ref in referencias.items():
            fechas_bronze.add(fecha_ref)

            registros_trazabilidad.append({
                "fecha_gold_utc": fecha,
                "tipo_referencia": funcion,
                "fecha_fuente_utc": fecha_ref,
                "valor_gold": fila[
                    "precio_spot"
                    if funcion == "objetivo"
                    else f"precio_{funcion}"
                ],
                "regla": (
                    "Media de cuatro observaciones "
                    "cuarto-horarias completas"
                ),
                "indicador_id": 600,
                "geo_id": 3,
            })

    # Se conservan las observaciones Bronze de las
    # horas involucradas, con su archivo de procedencia.
    bronze = resultado_precio["bronze"].copy()

    bronze["hora_utc"] = (
        bronze["fecha_utc"].dt.floor("1h")
    )

    entrada = bronze.loc[
        bronze["hora_utc"].isin(fechas_bronze)
    ].copy()

    entrada = entrada.sort_values("fecha_utc")

    guardar_csv(
        entrada[
            [
                "fecha_utc",
                "hora_utc",
                "valor",
                "archivo_origen",
            ]
        ],
        SAMPLE / "entrada_bronze_trazable.csv",
    )

    # Vincular cada referencia Gold con los
    # archivos Bronze que aportan las observaciones.
    archivos_por_hora = (
        entrada.groupby("hora_utc")["archivo_origen"]
        .agg(
            lambda x: "; ".join(
                sorted(set(x))
            )
        )
        .to_dict()
    )

    trazabilidad = pd.DataFrame(
        registros_trazabilidad
    )

    trazabilidad["archivos_origen"] = (
        trazabilidad["fecha_fuente_utc"]
        .map(archivos_por_hora)
        .fillna("")
    )

    guardar_csv(
        trazabilidad,
        SAMPLE / "trazabilidad_muestra.csv",
    )


# ============================================================
# 8. INFORME TECNICO EN MARKDOWN
# ============================================================

def crear_informe_markdown(
    resultados,
    gold_stats,
    desde,
    hasta,
):
    lineas = [
        "# Informe tecnico - Entrega 02",
        "",
        "## Periodo procesado",
        "",
        f"- Desde: {desde}",
        f"- Hasta: {hasta}",
        "- Zona temporal local: Europe/Madrid",
        "- Claves temporales internas: UTC",
        "",
        "## Unidades y reglas de agregacion",
        "",
        "| Indicador | Unidad | Frecuencia | Regla |",
        "|---|---|---|---|",
    ]

    for indicador, cfg in CONFIG.items():
        lineas.append(
            f"| {indicador} | {cfg['unidad']} | "
            f"{cfg['frecuencia_minutos']} min | "
            f"{cfg['agregacion']} |"
        )

    lineas.extend([
        "",
        "Las horas solo se consideran validas si incluyen "
        "todos los intervalos temporales esperados.",
        "",
        "Las frecuencias indicadas corresponden a la "
        "demostracion de 2026; no se extrapolan "
        "automaticamente a diez años.",
        "",
        "Las unidades y la equivalencia de las "
        "agregaciones deben contrastarse con los "
        "metadatos oficiales antes del entrenamiento.",
        "",
        "## Recuentos por indicador",
        "",
        "| ID | Bronze leidas | Antes de agregar | "
        "Horas validas Silver | Parciales | Sin datos | "
        "Duplicados identicos | Conflictos |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])

    for indicador in CONFIG:
        st = resultados[str(indicador)]

        lineas.append(
            f"| {indicador} | "
            f"{st['filas_bronze_leidas']} | "
            f"{st['filas_validas_antes_agregar']} | "
            f"{st['horas_silver_validas']} | "
            f"{st['horas_parciales']} | "
            f"{st['horas_sin_datos']} | "
            f"{st['duplicados_identicos']} | "
            f"{st['instantes_contradictorios']} |"
        )

    lineas.extend([
        "",
        "## Dataset Gold",
        "",
        f"- Horas solicitadas: "
        f"{gold_stats['horas_periodo_solicitado']}",
        f"- Filas Gold: {gold_stats['filas_gold']}",
        f"- Horas excluidas por precio o retardos: "
        f"{gold_stats['horas_excluidas_por_objetivo_o_lags']}",
        "",
        "Cada fila Gold representa una hora de entrega "
        "electrica y contiene el precio objetivo, "
        "retardos de 48 y 168 horas y calendario.",
        "",
        "Las previsiones de demanda y solar quedan en "
        "Silver hasta verificar su disponibilidad "
        "en el momento de prediccion.",
        "",
        "## Trazabilidad",
        "",
        "- `data/sample/entrada_bronze_trazable.csv`",
        "- `data/sample/muestra_gridmind_gold.csv`",
        "- `data/sample/trazabilidad_muestra.csv`",
        "",
        "El archivo de trazabilidad relaciona "
        "observaciones Bronze, sus archivos de origen "
        "y las horas Gold seleccionadas.",
        "",
        "## Informes de calidad",
        "",
        "- `data/processed/cobertura_entrega02.csv`",
        "- `data/processed/huecos_entrega02.csv`",
        "- `data/processed/conflictos_entrega02.csv`",
        "- `data/processed/informe_entrega02.json`",
        "",
        "## Limitaciones",
        "",
        "La validacion depende de la frecuencia "
        "configurada para 2026. Antes de procesar "
        "periodos historicos anteriores es necesario "
        "definir los cambios de resolucion por indicador.",
        "",
        "No se han entrenado modelos de ML.",
    ])

    ruta = PROCESSED / "resumen_entrega02.md"

    ruta.write_text(
        "\n".join(lineas) + "\n",
        encoding="utf-8",
    )


# ============================================================
# 9. EJECUCION PRINCIPAL
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Preparacion Bronze -> Silver -> Gold "
            "de GridMind AI"
        )
    )

    parser.add_argument(
        "--desde",
        default="2026-08-01",
    )

    parser.add_argument(
        "--hasta",
        default="2026-09-30",
    )

    args = parser.parse_args()

    desde = pd.Timestamp(args.desde)
    hasta = pd.Timestamp(args.hasta)

    if desde > hasta:
        parser.error(
            "--desde no puede ser posterior a --hasta"
        )

    # La frecuencia esta configurada para 2026.
    # Evitar validaciones incorrectas de periodos antiguos.
    if desde.year != 2026 or hasta.year != 2026:
        parser.error(
            "Esta version valida la granularidad de 2026. "
            "Para otros años hay que configurar las "
            "frecuencias historicas por indicador."
        )

    inicio_local = desde.tz_localize(TIMEZONE)

    fin_local = (
        hasta + pd.Timedelta(days=1)
    ).tz_localize(TIMEZONE)

    inicio_utc = inicio_local.tz_convert("UTC")
    fin_utc = fin_local.tz_convert("UTC")

    for carpeta in (
        PROCESSED,
        SILVER,
        GOLD,
        SAMPLE,
    ):
        carpeta.mkdir(
            parents=True,
            exist_ok=True,
        )

    resultados = {}
    coberturas = []
    conflictos = []
    precio_procesado = None

    print("\n=== GRIDMIND AI - ENTREGA 02 ===")
    print(f"Periodo: {args.desde} a {args.hasta}\n")

    # --------------------------------------------------------
    # Procesamiento de cada indicador
    # --------------------------------------------------------

    for indicador, cfg in CONFIG.items():
        print(
            f"Procesando {indicador}: "
            f"{cfg['nombre']}",
            flush=True,
        )

        # El precio necesita 168 horas anteriores
        # para crear el lag semanal.
        if indicador == 600:
            inicio_lectura = (
                inicio_utc
                - pd.Timedelta(hours=168)
            )
        else:
            inicio_lectura = inicio_utc

        resultado = limpiar_indicador(
            indicador,
            inicio_lectura,
            fin_utc,
        )

        estadisticas = resultado["estadisticas"]

        resultados[str(indicador)] = estadisticas

        # Silver exportado solo para el periodo solicitado.
        silver = resultado["silver"].copy()

        silver = silver.loc[
            (silver["fecha_utc"] >= inicio_utc)
            & (silver["fecha_utc"] < fin_utc)
        ]

        guardar_csv(
            silver,
            SILVER / f"{cfg['nombre']}_horario.csv",
        )

        # Cobertura de todo el periodo solicitado.
        cobertura = resultado["cobertura"].copy()

        cobertura = cobertura.loc[
            (cobertura["fecha_utc"] >= inicio_utc)
            & (cobertura["fecha_utc"] < fin_utc)
        ]

        estadisticas["horas_silver_periodo_solicitado"] = (
            len(silver)
        )

        estadisticas["horas_parciales_periodo"] = int(
            (cobertura["estado"] == "parcial").sum()
        )

        estadisticas["horas_sin_datos_periodo"] = int(
            (cobertura["estado"] == "sin_datos").sum()
        )

        coberturas.append(cobertura)
        conflictos.append(resultado["conflictos"])

        if indicador == 600:
            precio_procesado = resultado

        print(
            f"  Bronze: {estadisticas['filas_bronze_leidas']}"
        )
        print(
            f"  Antes de agregar: "
            f"{estadisticas['filas_validas_antes_agregar']}"
        )
        print(
            f"  Silver validas en periodo: {len(silver)}"
        )
        print(
            f"  Horas parciales: "
            f"{estadisticas['horas_parciales_periodo']}"
        )
        print(
            f"  Horas sin datos: "
            f"{estadisticas['horas_sin_datos_periodo']}"
        )
        print()

    # --------------------------------------------------------
    # Informes de cobertura y conflictos
    # --------------------------------------------------------

    cobertura_total = pd.concat(
        coberturas,
        ignore_index=True,
    )

    guardar_csv(
        cobertura_total,
        PROCESSED / "cobertura_entrega02.csv",
    )

    huecos = cobertura_total.loc[
        cobertura_total["estado"] != "completa"
    ].copy()

    guardar_csv(
        huecos,
        PROCESSED / "huecos_entrega02.csv",
    )

    conflictos_total = pd.concat(
        conflictos,
        ignore_index=True,
    )

    guardar_csv(
        conflictos_total,
        PROCESSED / "conflictos_entrega02.csv",
    )

    # Resumen diario de cobertura para GitHub.
    cobertura_total["dia_local"] = (
        cobertura_total["fecha_utc"]
        .dt.tz_convert(TIMEZONE)
        .dt.date
    )

    resumen_diario = (
        cobertura_total.groupby(
            ["indicador_id", "dia_local", "estado"]
        )
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )

    guardar_csv(
        resumen_diario,
        SAMPLE / "resumen_cobertura_diaria.csv",
    )

    # --------------------------------------------------------
    # Gold
    # --------------------------------------------------------

    gold, gold_stats = crear_gold(
        precio_procesado,
        inicio_utc,
        fin_utc,
    )

    guardar_csv(
        gold,
        GOLD / "dataset_gridmind_gold.csv",
    )

    crear_muestras(
        gold,
        precio_procesado,
    )

    # --------------------------------------------------------
    # Informe JSON
    # --------------------------------------------------------

    informe = {
        "proyecto": "GridMind AI",
        "entrega": "02 - Datos y preparacion",
        "desde_local": args.desde,
        "hasta_local": args.hasta,
        "zona_temporal": TIMEZONE,
        "indicadores": resultados,
        "gold": gold_stats,
        "huecos_detectados": len(huecos),
        "instantes_con_conflictos": sum(
            x["instantes_contradictorios"]
            for x in resultados.values()
        ),
        "advertencias": [
            "Frecuencias configuradas para 2026.",
            "Verificar las unidades con metadatos oficiales.",
            "Validar las reglas de agregacion del precio.",
            "Verificar disponibilidad de predictores antes de ML.",
        ],
    }

    guardar_json(
        informe,
        PROCESSED / "informe_entrega02.json",
    )

    crear_informe_markdown(
        resultados,
        gold_stats,
        args.desde,
        args.hasta,
    )

    # --------------------------------------------------------
    # Resultado final
    # --------------------------------------------------------

    print("=== RESULTADO FINAL ===")
    print(f"Gold: {len(gold)} filas")
    print(f"Horas incompletas o ausentes: {len(huecos)}")
    print(f"Filas con conflictos: {len(conflictos_total)}")

    print("\nArchivos generados en:")
    print(f"  {SILVER}")
    print(f"  {GOLD}")
    print(f"  {SAMPLE}")
    print(f"  {PROCESSED}")

    print(
        "\nDocumento del profesor conservado sin cambios."
    )


if __name__ == "__main__":
    main()
