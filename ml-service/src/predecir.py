
"""
GridMind AI - Motor experimental de prediccion horaria.

- Carga el modelo entrenado desde ml-service/models/modelo_final.joblib.
- Consulta precios historicos en PostgreSQL.
- Homogeneiza a resolucion horaria.
- Construye las 18 variables del experimento.
- Predice las 24 horas del dia UTC solicitado.
- Guarda las predicciones en CSV y JSON.

Ejecutar desde la raiz del proyecto:
    python -u ml-service/src/predecir.py

Para una fecha concreta:
    python -u ml-service/src/predecir.py --fecha 2026-11-22
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from limpieza_predicciones import limpiar_predicciones

# -----------------------------------------------------------
# 1. RUTAS Y CONFIGURACION
# -----------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = ROOT / "ml-service" / "models" / "modelo_final.joblib"
OUTPUT_DIR = ROOT / "ml-service" / "predictions" / "diario"

load_dotenv(ROOT / ".env")

INDICADOR_PRECIO = 600
GEO_ESPANA = 3

FEATURES = [
    "hora",
    "dia_semana",
    "mes",
    "fin_semana",
    "hora_sin",
    "hora_cos",
    "semana_sin",
    "semana_cos",
    "mes_sin",
    "mes_cos",
    "precio_lag_48h",
    "precio_lag_72h",
    "precio_lag_168h",
    "precio_lag_336h",
    "precio_media_24h",
    "precio_std_24h",
    "precio_media_168h",
    "precio_std_168h",
]


# -----------------------------------------------------------
# 2. CONEXION A POSTGRESQL
# -----------------------------------------------------------

def conectar_postgres():
    try:
        import psycopg2
    except ImportError as exc:
        raise RuntimeError(
            "Falta psycopg2. Instala: "
            "python -m pip install psycopg2-binary"
        ) from exc

    config = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "dbname": os.getenv("PGDATABASE", "gridmind_ai"),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", ""),
        "connect_timeout": 10,
    }

    conn = psycopg2.connect(**config)

    # Garantiza que los timestamps con zona se devuelven en UTC.
    with conn.cursor() as cursor:
        cursor.execute("SET TIME ZONE 'UTC'")

    return conn


def detectar_columnas(conn):
    """
    Identifica nombres habituales de las columnas de mediciones.
    Si tu esquema usa otros nombres, indica cuales faltan.
    """

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'mediciones'
            ORDER BY ordinal_position
            """
        )
        columnas = cursor.fetchall()

    if not columnas:
        raise RuntimeError(
            "No se encuentra public.mediciones en PostgreSQL."
        )

    disponibles = {nombre: tipo for nombre, tipo in columnas}

    candidatos = {
        "fecha": [
            "fecha_hora_utc",
            "fecha_utc",
            "datetime_utc",
            "timestamp_utc",
            "fecha_hora",
            "datetime",
            "timestamp",
            "fecha",
            "instante",
        ],
        "valor": [
            "valor",
            "value",
            "precio",
            "valor_numerico",
        ],
        "indicador": [
            "indicador_id",
            "indicator_id",
            "id_indicador",
        ],
        "geo": [
            "geo_id",
            "geografia_id",
            "id_geo",
        ],
    }

    resultado = {}

    for clave, opciones in candidatos.items():
        resultado[clave] = next(
            (nombre for nombre in opciones if nombre in disponibles),
            None,
        )

    faltantes = [
        clave for clave, nombre in resultado.items()
        if nombre is None
    ]

    if faltantes:
        raise RuntimeError(
            "No se identificaron las columnas: "
            f"{faltantes}. Columnas reales de mediciones: "
            f"{list(disponibles)}. "
            "Adapta los candidatos de detectar_columnas()."
        )

    tipo_fecha = disponibles[resultado["fecha"]]

    if tipo_fecha == "timestamp without time zone":
        print(
            "AVISO: la columna temporal no tiene zona horaria. "
            "El script presupone que almacena UTC. "
            "Compruebalo antes de utilizar sus predicciones."
        )

    print("\nColumnas PostgreSQL detectadas:")
    for clave, nombre in resultado.items():
        print(f"  {clave}: {nombre}")

    return resultado


def validar_integridad_horaria(conn, columnas, inicio, fin):
    """
    Verifica que cada hora tenga una estructura válida:
    - 1 medición en el minuto 00.
    - 4 mediciones en 00, 15, 30 y 45.
    """

    from psycopg2 import sql

    query = sql.SQL("""
        SELECT
            {fecha}
        FROM public.mediciones
        WHERE {indicador} = %s
          AND {geo} = %s
          AND {fecha} >= %s
          AND {fecha} < %s
        ORDER BY {fecha}
    """).format(
        fecha=sql.Identifier(columnas["fecha"]),
        indicador=sql.Identifier(columnas["indicador"]),
        geo=sql.Identifier(columnas["geo"]),
    )

    with conn.cursor() as cursor:
        cursor.execute(
            query,
            (
                INDICADOR_PRECIO,
                GEO_ESPANA,
                inicio.to_pydatetime(),
                fin.to_pydatetime(),
            ),
        )
        filas = cursor.fetchall()

    if not filas:
        raise RuntimeError(
            "No se encontraron mediciones para validar."
        )

    fechas = pd.to_datetime(
        [fila[0] for fila in filas],
        utc=True,
    )

    temporal = pd.DataFrame({"fecha": fechas})
    temporal["hora"] = temporal["fecha"].dt.floor("h")
    temporal["minuto"] = temporal["fecha"].dt.minute

    resumen = temporal.groupby("hora")["minuto"].agg(
        lambda x: tuple(sorted(x))
    )

    patrones_validos = {
        (0,),
        (0, 15, 30, 45),
    }

    invalidas = resumen[
        ~resumen.isin(patrones_validos)
    ]

    if not invalidas.empty:
        raise RuntimeError(
            "Se encontraron horas incompletas o "
            "con frecuencias irregulares:\n"
            f"{invalidas.head(10).to_string()}"
        )

    horas_esperadas = pd.date_range(
        start=inicio,
        end=fin - pd.Timedelta(hours=1),
        freq="h",
        tz="UTC",
    )

    horas_faltantes = horas_esperadas.difference(
        resumen.index
    )

    if len(horas_faltantes):
        raise RuntimeError(
            "Faltan horas completas en el histórico:\n"
            f"{horas_faltantes[:10].tolist()}"
        )

    print("\nIntegridad horaria validada:")
    print(f"  Horas comprobadas: {len(resumen)}")
    print("  Patrones admitidos: (00) o (00,15,30,45)")
    print("  Horas incompletas: 0")



def cargar_historico(conn, columnas, fecha_objetivo):
    """
    Consulta datos necesarios para lags de hasta 336h.

    Momento simulado de emision:
        00:00 UTC del dia anterior al objetivo.

    Ninguna observacion igual o posterior a ese instante
    se utiliza para construir variables.
    """

    from psycopg2 import sql

    inicio_objetivo = pd.Timestamp(
        fecha_objetivo, tz="UTC"
    )

    fecha_emision = inicio_objetivo - pd.Timedelta(days=1)

    # Incluimos margen para retardos y ventanas moviles.
    inicio_consulta = (
        inicio_objetivo - pd.Timedelta(days=20)
    )

    # DATE_TRUNC agrupa las mediciones de 15 minutos
    # dentro de su hora UTC correspondiente.
    query = sql.SQL(
        """
        SELECT
            DATE_TRUNC('hour', {fecha}) AS fecha_hora,
            AVG({valor}::double precision) AS precio_spot,
            COUNT(*) AS mediciones_hora
        FROM public.mediciones
        WHERE {indicador} = %s
          AND {geo} = %s
          AND {fecha} >= %s
          AND {fecha} < %s
        GROUP BY DATE_TRUNC('hour', {fecha})
        ORDER BY fecha_hora
        """
    ).format(
        fecha=sql.Identifier(columnas["fecha"]),
        valor=sql.Identifier(columnas["valor"]),
        indicador=sql.Identifier(columnas["indicador"]),
        geo=sql.Identifier(columnas["geo"]),
    )

    with conn.cursor() as cursor:
        cursor.execute(
            query,
            (
                INDICADOR_PRECIO,
                GEO_ESPANA,
                inicio_consulta.to_pydatetime(),
                fecha_emision.to_pydatetime(),
            ),
        )
        filas = cursor.fetchall()

    if not filas:
        raise RuntimeError(
            "No se encontraron precios historicos para "
            "el indicador 600 y geo 3."
        )

    df = pd.DataFrame(
        filas,
        columns=[
            "fecha_hora",
            "precio_spot",
            "mediciones_hora",
        ],
    )

    df["fecha_hora"] = pd.to_datetime(
        df["fecha_hora"], utc=True
    )

    df["precio_spot"] = pd.to_numeric(
        df["precio_spot"], errors="coerce"
    )

    df = df.sort_values("fecha_hora")

    df = df.drop_duplicates(
        subset=["fecha_hora"],
        keep="last",
    )

    # Comprobacion de disponibilidad temporal.
    if (df["fecha_hora"] >= fecha_emision).any():
        raise RuntimeError(
            "Se han recuperado datos posteriores "
            "al momento de emision simulado."
        )

    print("\nHistorico consultado:")
    print(f"  Horas disponibles: {len(df):,}")
    print(f"  Primera hora: {df['fecha_hora'].min()}")
    print(f"  Ultima hora: {df['fecha_hora'].max()}")
    print(f"  Emision simulada: {fecha_emision}")

    return df, fecha_emision


# -----------------------------------------------------------
# 3. CONSTRUCCION DE VARIABLES
# -----------------------------------------------------------


def construir_variables(df, fecha_objetivo):
    """
    Construir las mismas 18 variables utilizadas
    en scripts/construir_gold.py.

    El horizonte objetivo es un dia UTC de 24 horas.
    Las variables de calendario se calculan en
    Europe/Madrid, igual que durante el entrenamiento.
    """

    inicio = pd.Timestamp(fecha_objetivo, tz="UTC")
    fin = inicio + pd.Timedelta(hours=23)

    # Indice horario continuo para que los desplazamientos
    # representen horas reales y no filas separadas por huecos.
    indice = pd.date_range(
        start=inicio - pd.Timedelta(days=20),
        end=fin,
        freq="h",
        tz="UTC",
    )

    serie = (
        df.set_index("fecha_hora")["precio_spot"]
        .reindex(indice)
    )

    features = pd.DataFrame(index=indice)

    # IMPORTANTE: el entrenamiento utiliza Europe/Madrid.
    local = indice.tz_convert("Europe/Madrid")

    # --------------------------------------------------
    # 1. Calendario: IDENTICO a construir_gold.py
    # --------------------------------------------------

    features["hora"] = local.hour
    features["dia_semana"] = local.dayofweek
    features["mes"] = local.month

    features["fin_semana"] = (
        local.dayofweek >= 5
    ).astype(int)

    # --------------------------------------------------
    # 2. Variables ciclicas: IDENTICAS al entrenamiento
    # --------------------------------------------------

    features["hora_sin"] = np.sin(
        2 * np.pi * local.hour / 24
    )

    features["hora_cos"] = np.cos(
        2 * np.pi * local.hour / 24
    )

    features["semana_sin"] = np.sin(
        2 * np.pi * local.dayofweek / 7
    )

    features["semana_cos"] = np.cos(
        2 * np.pi * local.dayofweek / 7
    )

    features["mes_sin"] = np.sin(
        2 * np.pi * (local.month - 1) / 12
    )

    features["mes_cos"] = np.cos(
        2 * np.pi * (local.month - 1) / 12
    )

    # --------------------------------------------------
    # 3. Retardos historicos
    # --------------------------------------------------

    for lag in (48, 72, 168, 336):
        features[f"precio_lag_{lag}h"] = (
            serie.shift(lag)
        )

    # --------------------------------------------------
    # 4. Estadisticas historicas
    # --------------------------------------------------

    historico = serie.shift(48)

    for ventana in (24, 168):
        features[f"precio_media_{ventana}h"] = (
            historico
            .rolling(
                window=ventana,
                min_periods=ventana,
            )
            .mean()
        )

        features[f"precio_std_{ventana}h"] = (
            historico
            .rolling(
                window=ventana,
                min_periods=ventana,
            )
            .std()
        )

    # --------------------------------------------------
    # 5. Seleccionar el dia objetivo
    # --------------------------------------------------

    X = features.loc[
        inicio:fin,
        FEATURES,
    ].copy()

    if len(X) != 24:
        raise RuntimeError(
            f"Se esperaban 24 horas y hay {len(X)}."
        )

    if X.isna().any().any():
        faltantes = X.isna().sum()
        faltantes = faltantes[faltantes > 0]

        raise RuntimeError(
            "Faltan datos historicos necesarios:\n"
            f"{faltantes.to_string()}"
        )

    if not np.isfinite(
        X.to_numpy(dtype=float)
    ).all():
        raise RuntimeError(
            "Se detectaron valores no finitos "
            "en las variables predictoras."
        )

    print("\nVariables verificadas:")
    print(f"  Filas: {len(X)}")
    print(f"  Variables: {len(X.columns)}")
    print("  Calendario: Europe/Madrid")
    print("  Retardos: 48h, 72h, 168h, 336h")
    print("  Ventanas: 24h, 168h")
    print("  Valores nulos: 0")

    return X



# -----------------------------------------------------------
# 4. CARGA DEL MODELO
# -----------------------------------------------------------

def cargar_modelo():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"No existe el modelo: {MODEL_PATH}\n"
            "Ejecuta antes ml-service/src/entrenar_modelos.py"
        )

    # Cargar exclusivamente modelos generados por nosotros.
    artefacto = joblib.load(MODEL_PATH)

    if isinstance(artefacto, dict):
        modelo = (
            artefacto.get("modelo")
            or artefacto.get("model")
            or artefacto.get("pipeline")
        )

        columnas_guardadas = (
            artefacto.get("features")
            or artefacto.get("feature_columns")
            or artefacto.get("columnas")
        )

        # Si el entrenamiento guardo un escalador por separado,
        # es imprescindible reconstruir exactamente ese proceso.
        if (
            artefacto.get("scaler") is not None
            and not hasattr(modelo, "steps")
        ):
            raise RuntimeError(
                "El artefacto incluye un scaler separado. "
                "Es necesario aplicar exactamente ese scaler "
                "antes de realizar predicciones."
            )

    else:
        modelo = artefacto
        columnas_guardadas = None

    if modelo is None or not hasattr(modelo, "predict"):
        raise RuntimeError(
            "No se pudo localizar un modelo con metodo predict "
            "dentro del archivo joblib."
        )

    # Verificar nombres y orden usados durante el entrenamiento.
    if columnas_guardadas is not None:
        columnas_guardadas = list(columnas_guardadas)

        if columnas_guardadas != FEATURES:
            raise RuntimeError(
                "Las variables guardadas con el modelo "
                "no coinciden con las de inferencia.\n"
                f"Guardadas: {columnas_guardadas}\n"
                f"Inferencia: {FEATURES}"
            )

    if hasattr(modelo, "feature_names_in_"):
        columnas_modelo = list(
            modelo.feature_names_in_
        )

        if columnas_modelo != FEATURES:
            raise RuntimeError(
                "El modelo espera variables distintas.\n"
                f"Modelo: {columnas_modelo}\n"
                f"Script: {FEATURES}"
            )

    if hasattr(modelo, "n_features_in_"):
        if modelo.n_features_in_ != len(FEATURES):
            raise RuntimeError(
                "El numero de variables no coincide "
                "con el entrenamiento."
            )

    print("\nModelo cargado:")
    print(f"  Archivo: {MODEL_PATH.name}")
    print(f"  Clase: {type(modelo).__name__}")
    print(f"  Variables: {len(FEATURES)}")

    return modelo


def cargar_prediccion_guardada(fecha_objetivo):
    """
    Recupera una prediccion diaria existente.

    No modifica los archivos originales.
    Admite el formato JSON antiguo y el nuevo.
    """
    ruta = (
        OUTPUT_DIR
        / f"prediccion_{fecha_objetivo}.json"
    )

    if not ruta.is_file():
        return None

    with ruta.open("r", encoding="utf-8") as fichero:
        contenido = json.load(fichero)

    if contenido.get("fecha_objetivo_utc") != str(fecha_objetivo):
        raise RuntimeError(
            f"Fecha objetivo incorrecta en {ruta.name}"
        )

    originales = contenido.get("predicciones", [])

    if len(originales) != 24:
        raise RuntimeError(
            f"El archivo {ruta.name} no contiene 24 horas."
        )

    registros = []

    for item in originales:
        fecha_hora = pd.to_datetime(
            item["fecha_hora_utc"],
            utc=True,
        )

        precio = item.get(
            "precio_estimado_eur_mwh",
            item.get("precio_estimado"),
        )

        if precio is None:
            raise RuntimeError(
                f"Falta el precio estimado en {ruta.name}"
            )

        precio = float(precio)

        if not np.isfinite(precio):
            raise RuntimeError(
                f"Precio no valido en {ruta.name}"
            )

        registros.append({
            "fecha_hora_utc": fecha_hora,
            "precio_estimado_eur_mwh": precio,
            "modelo": "Ridge",
        })

    resultado = pd.DataFrame(registros)
    resultado = resultado.sort_values(
        "fecha_hora_utc"
    ).reset_index(drop=True)

    inicio = pd.Timestamp(
        str(fecha_objetivo),
        tz="UTC",
    )

    horas_esperadas = pd.date_range(
        start=inicio,
        periods=24,
        freq="h",
    )

    horas_obtenidas = pd.DatetimeIndex(
        resultado["fecha_hora_utc"]
    )

    if not horas_obtenidas.equals(horas_esperadas):
        raise RuntimeError(
            f"Las horas guardadas en {ruta.name} "
            "no coinciden con el dia objetivo UTC."
        )

    print(
        f"\nPREDICCION RECUPERADA: {ruta.name}"
    )
    print(
        "Se conservan los valores originales. "
        "No se vuelve a ejecutar Ridge."
    )

    return resultado

# -----------------------------------------------------------
# 5. PREDICCION Y EXPORTACION
# -----------------------------------------------------------

def predecir(fecha_objetivo):
    print("=" * 58)
    print("GRIDMIND AI - PREDICCION HORARIA EXPERIMENTAL")
    print("=" * 58)
    print(f"Fecha objetivo UTC: {fecha_objetivo}")

    # Primero recuperar la prediccion original.
    # Nunca recalcular ni sobrescribir una fecha guardada.
    existente = cargar_prediccion_guardada(
        fecha_objetivo
    )

    if existente is not None:
        return existente

    modelo = cargar_modelo()
    conn = conectar_postgres()

    try:
        columnas = detectar_columnas(conn)

        historico, fecha_emision = cargar_historico(
            conn,
            columnas,
            fecha_objetivo,
        )

        inicio_objetivo = pd.Timestamp(
            fecha_objetivo,
            tz="UTC",
        )

        validar_integridad_horaria(
            conn,
            columnas,
            inicio_objetivo - pd.Timedelta(days=20),
            fecha_emision,
        )

    finally:
        conn.close()


    X = construir_variables(
        historico,
        fecha_objetivo,
    )

    valores = np.asarray(
        modelo.predict(X),
        dtype=float,
    ).reshape(-1)

    if len(valores) != 24:
        raise RuntimeError(
            "El modelo no ha generado 24 predicciones."
        )

    if not np.isfinite(valores).all():
        raise RuntimeError(
            "El modelo ha generado valores no finitos."
        )

    resultado = pd.DataFrame({
        "fecha_hora_utc": X.index,
        "precio_estimado_eur_mwh": valores,
        "modelo": "Ridge",
    })

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    archivo_csv = (
        OUTPUT_DIR
        / f"prediccion_{fecha_objetivo}.csv"
    )

    archivo_json = (
        OUTPUT_DIR
        / f"prediccion_{fecha_objetivo}.json"
    )

    contenido_json = {
        "proyecto": "GridMind AI",
        "fecha_registro_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "modelo": "Ridge",
        "tipo": "prediccion_experimental",
        "fecha_objetivo_utc": str(fecha_objetivo),
        "fecha_emision_simulada_utc": (
            fecha_emision.isoformat()
        ),
        "unidad": "EUR/MWh",
        "total_predicciones": len(resultado),
        "advertencia": (
            "Resultado experimental. Pendiente de "
            "validacion operativa de disponibilidad "
            "temporal y correspondencia de variables."
        ),
        "predicciones": [
            {
                "fecha_hora_utc": (
                    fila.fecha_hora_utc.isoformat()
                ),
                "precio_estimado_eur_mwh": round(
                    float(fila.precio_estimado_eur_mwh),
                    4,
                ),
            }
            for fila in resultado.itertuples(index=False)
        ],
    }

    
    # Crear el JSON solo si NO existe.
    # "x" impide sobrescribir un registro anterior.
    with archivo_json.open(
        "x",
        encoding="utf-8",
    ) as f:
        json.dump(
            contenido_json,
            f,
            ensure_ascii=False,
            indent=2,
        )

    # El CSV es una copia de consulta del mismo resultado.
    resultado.to_csv(
        archivo_csv,
        index=False,
        encoding="utf-8-sig",
    )


    print("\n" + "-" * 58)
    print("PREDICCIONES")
    print("-" * 58)

    vista = resultado.copy()

    vista["hora_utc"] = (
        vista["fecha_hora_utc"]
        .dt.strftime("%H:%M")
    )

    vista["precio_estimado_eur_mwh"] = (
        vista["precio_estimado_eur_mwh"]
        .round(2)
    )

    print(
        vista[
            ["hora_utc", "precio_estimado_eur_mwh"]
        ].to_string(index=False)
    )

    print("\nResumen:")
    print(f"  Predicciones: {len(resultado)}")
    print(
        "  Precio medio estimado: "
        f"{valores.mean():.2f} EUR/MWh"
    )
    print(
        "  Precio minimo estimado: "
        f"{valores.min():.2f} EUR/MWh"
    )
    print(
        "  Precio maximo estimado: "
        f"{valores.max():.2f} EUR/MWh"
    )

    print("\nArchivos generados:")
    print(f"  CSV: {archivo_csv}")
    print(f"  JSON: {archivo_json}")

    print("\nAVISO: prediccion experimental, no operativa.")

    try:
        limpiar_predicciones(aplicar=True)
    except OSError as exc:
        print(
            "\nAVISO: No se pudo completar "
            f"la limpieza automática: {exc}"
        )

    return resultado


# -----------------------------------------------------------
# 6. EJECUCION
# -----------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Prediccion horaria experimental GridMind AI"
        )
    )

    parser.add_argument(
        "--fecha",
        type=str,
        default=None,
        help="Dia objetivo UTC, formato YYYY-MM-DD",
    )

    args = parser.parse_args()

    if args.fecha:
        try:
            fecha = datetime.strptime(
                args.fecha, "%Y-%m-%d"
            ).date()
        except ValueError:
            parser.error(
                "La fecha debe tener formato YYYY-MM-DD"
            )
    else:
        fecha = (
            datetime.now(timezone.utc).date()
            + timedelta(days=1)
        )

    try:
        predecir(fecha)
    except Exception as exc:
        print(
            f"\nERROR: {exc}",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
