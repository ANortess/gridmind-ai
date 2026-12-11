
"""
GridMind AI - Limpieza y archivo de predicciones.

- Maximo 7 predicciones operativas por carpeta.
- Maximo 7 dias de antiguedad.
- Conserva copias historicas antes del borrado.
- Nunca sobrescribe una prediccion archivada.
- No modifica ml-service/reports/demo.

Ejecutar desde TFM/:
    python ml-service/src/limpieza_predicciones.py
    python ml-service/src/limpieza_predicciones.py --aplicar
"""

import argparse
import hashlib
import re
import shutil
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BASE = ROOT / "ml-service" / "predictions"
HISTORICO = BASE / "historico_evaluacion"

MAX_PREDICCIONES = 7
MAX_DIAS = 7

CARPETAS = {
    "DIARIO": (
        BASE / "diario",
        re.compile(r"prediccion_(\d{4}-\d{2}-\d{2})\.(csv|json)"),
    ),
    "SEMANAL": (
        BASE / "semanal",
        re.compile(
            r"prediccion_semanal_(\d{4}-\d{2}-\d{2})\.(csv|json)"
        ),
    ),
}


def hash_archivo(ruta):
    resumen = hashlib.sha256()
    with ruta.open("rb") as fichero:
        for bloque in iter(lambda: fichero.read(1024 * 1024), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def archivar(archivo, destino):
    """
    Copia sin sobrescribir.

    Si existe una copia idéntica, la reutiliza.
    Si existe una diferente, detiene el proceso para
    evitar perder la predicción original.
    """
    destino.parent.mkdir(parents=True, exist_ok=True)

    try:
        with archivo.open("rb") as origen:
            with destino.open("xb") as copia:
                shutil.copyfileobj(origen, copia)
    except FileExistsError:
        if hash_archivo(archivo) != hash_archivo(destino):
            raise RuntimeError(
                f"Conflicto de archivo historico: {destino}"
            ) from None
        return False

    except Exception:
        # Evitar dejar una copia parcial.
        destino.unlink(missing_ok=True)
        raise

    if hash_archivo(archivo) != hash_archivo(destino):
        destino.unlink(missing_ok=True)
        raise RuntimeError(
            f"Fallo de integridad al archivar {archivo.name}"
        )

    return True


def limpiar_predicciones(aplicar=False):
    ahora = datetime.now(timezone.utc)
    limite = ahora - timedelta(days=MAX_DIAS)

    total_revisados = 0
    total_eliminados = 0
    total_predicciones = 0
    total_archivados = 0

    print("\n=== GRIDMIND AI - LIMPIEZA ===")
    print(f"Maximo por carpeta: {MAX_PREDICCIONES}")
    print(f"Antiguedad maxima: {MAX_DIAS} dias")
    print("Modo:", "BORRADO" if aplicar else "SIMULACION")

    for nombre, (carpeta, patron) in CARPETAS.items():
        carpeta.mkdir(parents=True, exist_ok=True)
        grupos = defaultdict(list)

        for archivo in carpeta.iterdir():
            if not archivo.is_file():
                continue

            coincidencia = patron.fullmatch(archivo.name)
            if coincidencia is None:
                continue

            fecha = coincidencia.group(1)

            try:
                datetime.strptime(fecha, "%Y-%m-%d")
            except ValueError:
                continue

            grupos[fecha].append(archivo)

        fechas = sorted(grupos.keys(), reverse=True)
        conservar = set(fechas[:MAX_PREDICCIONES])
        total_predicciones += len(fechas)

        destino_carpeta = HISTORICO / nombre.lower()

        print(f"\n--- {nombre} ---")
        print(f"Predicciones encontradas: {len(fechas)}")

        # Primero asegurar TODAS las copias historicas.
        # Si una copia falla, no se borra nada de esta carpeta.
        if aplicar:
            for fecha in fechas:
                for archivo in grupos[fecha]:
                    destino = destino_carpeta / archivo.name

                    if archivar(archivo, destino):
                        total_archivados += 1
                        print(f"ARCHIVADO: {archivo.name}")

        for fecha in fechas:
            archivos = grupos[fecha]
            total_revisados += len(archivos)

            ultima_modificacion = max(
                datetime.fromtimestamp(
                    archivo.stat().st_mtime,
                    tz=timezone.utc,
                )
                for archivo in archivos
            )

            demasiado_antigua = ultima_modificacion < limite
            fuera_del_limite = fecha not in conservar

            if not (demasiado_antigua or fuera_del_limite):
                continue

            motivos = []
            if demasiado_antigua:
                motivos.append("mas de 7 dias")
            if fuera_del_limite:
                motivos.append("supera el maximo de 7")

            accion = "ELIMINAR" if aplicar else "SE ELIMINARIA"
            print(f"{accion}: {fecha} ({', '.join(motivos)})")

            for archivo in archivos:
                if aplicar:
                    # Solo borrar si la copia historica es identica.
                    destino = destino_carpeta / archivo.name
                    if (
                        not destino.is_file()
                        or hash_archivo(archivo) != hash_archivo(destino)
                    ):
                        raise RuntimeError(
                            f"No hay copia segura de {archivo.name}"
                        )

                    archivo.unlink()
                    total_eliminados += 1

                print(f"  - {archivo.name}")

        if aplicar:
            print("Limpieza aplicada.")
        else:
            print("Simulacion completada para esta carpeta.")

    print("\n--- RESUMEN ---")
    print(f"Predicciones revisadas: {total_predicciones}")
    print(f"Archivos revisados: {total_revisados}")
    print(f"Archivos archivados: {total_archivados}")
    print(f"Archivos eliminados: {total_eliminados}")
    print("Protegido: ml-service/reports/demo/")

    return {
        "predicciones": total_predicciones,
        "archivos_revisados": total_revisados,
        "archivos_archivados": total_archivados,
        "archivos_eliminados": total_eliminados,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--aplicar", action="store_true")
    argumentos = parser.parse_args()

    limpiar_predicciones(aplicar=argumentos.aplicar)
