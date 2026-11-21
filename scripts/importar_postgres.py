
#!/usr/bin/env python3
"""GridMind AI: importación incremental de CSV Silver a PostgreSQL."""

import argparse
import csv
import getpass
import hashlib
import os
import time
from pathlib import Path

import psycopg
from mantener_historico import ventana, mantener
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
SILVER = ROOT / "data" / "processed" / "silver"
CATALOGO = ROOT / "data" / "processed" / "metadata" / "01_catalogo_indicadores.csv"
IDS = [600, 544, 1293, 542, 14, 12, 9, 4, 1, 25, 10037, 10043]


def conectar():
    host = os.getenv("PGHOST", "localhost")
    puerto = os.getenv("PGPORT", "5432")
    base = os.getenv("PGDATABASE", "gridmind_ai")
    usuario = os.getenv("PGUSER", "postgres")
    password = os.getenv("PGPASSWORD")

    if password is None:
        password = getpass.getpass("Contraseña de PostgreSQL: ")

    conn = psycopg.connect(
        host=host, port=puerto, dbname=base, user=usuario,
        password=password, autocommit=True, connect_timeout=15
    )

    with conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        if cur.fetchone()[0] != "gridmind_ai":
            conn.close()
            raise RuntimeError("La conexión no apunta a gridmind_ai.")

    print(f"Conectado a PostgreSQL: {base}")
    return conn


def registrar_indicadores(conn):
    catalogo = {}

    if CATALOGO.exists():
        with CATALOGO.open(encoding="utf-8-sig", newline="") as f:
            for fila in csv.DictReader(f):
                try:
                    catalogo[int(fila["indicator_id"])] = fila
                except (ValueError, TypeError, KeyError):
                    continue
    else:
        print("AVISO: catálogo no encontrado; se usarán nombres provisionales.")

    with conn.transaction():
        with conn.cursor() as cur:
            for indicador in IDS:
                info = catalogo.get(indicador, {})
                cur.execute("""
                    INSERT INTO indicadores (indicator_id, nombre, nombre_corto, descripcion)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (indicator_id) DO UPDATE SET
                        nombre = EXCLUDED.nombre,
                        nombre_corto = EXCLUDED.nombre_corto,
                        descripcion = EXCLUDED.descripcion
                """, (
                    indicador,
                    info.get("name") or f"Indicador {indicador}",
                    info.get("short_name"),
                    info.get("description")
                ))

    print(f"Indicadores preparados: {len(IDS)}")


def buscar_archivos():
    archivos = []
    for indicador in IDS:
        carpeta = SILVER / f"indicador_{indicador}"
        if not carpeta.exists():
            print(f"AVISO: no existe {carpeta}")
            continue
        archivos.extend(sorted(carpeta.glob("????-??.csv")))
    return archivos


def calcular_hash(archivo):
    sha = hashlib.sha256()
    with archivo.open("rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(bloque)
    return sha.hexdigest()


def ya_importado(conn, indicador, ruta, hash_archivo):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT detalle FROM actualizaciones
                WHERE indicador_id = %s AND periodo = %s
                  AND accion = 'importar_silver'
                  AND estado = 'ok'
                ORDER BY id DESC LIMIT 1
        """, (indicador, ruta))
        fila = cur.fetchone()
        return fila is not None and fila[0] == hash_archivo


def crear_tabla_temporal(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TEMP TABLE IF NOT EXISTS staging_mediciones (
                indicator_id INTEGER,
                datetime_utc TIMESTAMPTZ,
                value DOUBLE PRECISION,
                geo_id INTEGER,
                geo_name TEXT,
                source_file TEXT
            ) ON COMMIT PRESERVE ROWS
        """)


def importar_archivo(conn, archivo, indicador, ruta, hash_archivo):
    inicio = time.perf_counter()
    with archivo.open(encoding="utf-8-sig", newline="") as f:
        if next(csv.reader(f), None) != ["indicator_id", "datetime_utc", "value", "geo_id", "geo_name", "source_file"]:
            raise ValueError(f"Cabecera Silver incorrecta: {archivo}")
    mes = datetime.strptime(archivo.stem, "%Y-%m").replace(tzinfo=timezone.utc)
    from mantener_historico import desplazar_mes

    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("TRUNCATE staging_mediciones")

            # COPY permite importar sin cargar todo el CSV en memoria.
            with cur.copy("""
                COPY staging_mediciones (
                    indicator_id, datetime_utc, value,
                    geo_id, geo_name, source_file
                )
                FROM STDIN WITH (FORMAT CSV, HEADER TRUE)
            """) as copia:
                with archivo.open("rb") as f:
                    for bloque in iter(lambda: f.read(1024 * 1024), b""):
                        copia.write(bloque)

            cur.execute("SELECT COUNT(*) FROM staging_mediciones")
            filas = cur.fetchone()[0]

            # Validar que los registros corresponden al indicador correcto.
            cur.execute("""
                SELECT COUNT(*) FROM staging_mediciones
                WHERE indicator_id IS DISTINCT FROM %s
                   OR datetime_utc IS NULL
                   OR datetime_utc < %s OR datetime_utc >= %s
                   OR geo_id IS NULL
                   OR value IS NULL
                   OR value IN ('Infinity'::float8, '-Infinity'::float8, 'NaN'::float8)
            """, (indicador, mes, desplazar_mes(mes, 1)))

            invalidas = cur.fetchone()[0]
            if invalidas:
                raise ValueError(f"{archivo.name}: {invalidas} registros inválidos.")

            # Verificar que no haya claves repetidas en el mismo CSV.
            cur.execute("""
                SELECT COUNT(*) FROM (
                    SELECT indicator_id, datetime_utc, geo_id
                    FROM staging_mediciones
                    GROUP BY indicator_id, datetime_utc, geo_id
                    HAVING COUNT(*) > 1
                ) AS duplicados
            """)
            if cur.fetchone()[0]:
                raise ValueError(f"{archivo.name}: claves duplicadas dentro del CSV.")

            # Insertar registros nuevos y actualizar los que hayan cambiado.
            cur.execute("""
                INSERT INTO mediciones (
                    indicator_id, fecha_utc, geo_id,
                    valor, geo_name, source_file
                )
                SELECT indicator_id, datetime_utc, geo_id,
                       value, geo_name, source_file
                FROM staging_mediciones
                ON CONFLICT (indicator_id, fecha_utc, geo_id)
                DO UPDATE SET
                    valor = EXCLUDED.valor,
                    geo_name = EXCLUDED.geo_name,
                    source_file = EXCLUDED.source_file
                WHERE (mediciones.valor, mediciones.geo_name, mediciones.source_file)
                  IS DISTINCT FROM
                      (EXCLUDED.valor, EXCLUDED.geo_name, EXCLUDED.source_file)
            """)
            modificadas = cur.rowcount

            # Guardar el registro de importación en la misma transacción.
            cur.execute("""
                INSERT INTO actualizaciones (
                    indicador_id, periodo, accion, estado, registros, detalle
                ) VALUES (%s, %s, 'importar_silver', 'ok', %s, %s)
            """, (indicador, ruta, filas, hash_archivo))

    return filas, modificadas, time.perf_counter() - inicio


def main():
    parser = argparse.ArgumentParser(description="Importar Silver a PostgreSQL")
    parser.add_argument("--limite", type=int, default=0, help="Máximo de CSV nuevos; 0 = todos")
    parser.add_argument("--forzar", action="store_true", help="Reimportar CSV ya registrados")
    parser.add_argument("--retencion", action="store_true", help="Aplicar retención tras validar los 120 meses cerrados")
    args = parser.parse_args()
    if args.retencion and args.limite:
        parser.error("No se permite retención con una importación parcial")
    corte, actual = ventana()

    if args.limite < 0:
        parser.error("--limite no puede ser negativo")

    if not SILVER.is_dir():
        raise SystemExit(f"No existe la carpeta Silver: {SILVER}")

    archivos = buscar_archivos()
    antiguos = sum(a.stem < corte.strftime("%Y-%m") for a in archivos)
    archivos = [a for a in archivos if a.stem >= corte.strftime("%Y-%m")]
    print(f"CSV anteriores a la ventana, excluidos: {antiguos}")
    if not archivos:
        raise SystemExit("No se encontraron archivos CSV Silver.")

    print("\n=== GRIDMIND AI - IMPORTACIÓN POSTGRESQL ===")
    print(f"Archivos encontrados: {len(archivos)}")

    conn = conectar()
    procesados = omitidos = total_filas = total_modificadas = 0

    try:
        registrar_indicadores(conn)
        crear_tabla_temporal(conn)

        for archivo in archivos:
            indicador = int(archivo.parent.name.replace("indicador_", ""))
            ruta = archivo.relative_to(ROOT).as_posix()
            hash_archivo = calcular_hash(archivo)

            if not args.forzar and ya_importado(conn, indicador, ruta, hash_archivo):
                omitidos += 1
                continue

            print(f"\nImportando {ruta}", flush=True)
            filas, modificadas, segundos = importar_archivo(
                conn, archivo, indicador, ruta, hash_archivo
            )

            procesados += 1
            total_filas += filas
            total_modificadas += modificadas

            print(
                f"  {filas:,} filas leídas | "
                f"{modificadas:,} insertadas/actualizadas | {segundos:.1f} s",
                flush=True
            )

            if args.limite and procesados >= args.limite:
                break

        if args.retencion:
            mantener(conn, IDS, corte, actual, aplicar=True)

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM mediciones")
            total_bd = cur.fetchone()[0]

        print("\n=== IMPORTACIÓN FINALIZADA ===")
        print(f"Archivos procesados: {procesados}")
        print(f"Archivos omitidos: {omitidos}")
        print(f"Filas leídas: {total_filas:,}")
        print(f"Filas insertadas/actualizadas: {total_modificadas:,}")
        print(f"Registros totales en PostgreSQL: {total_bd:,}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
