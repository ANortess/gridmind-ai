
"""
GridMind AI - Rutina diaria automatizada.

Orden de ejecución:
1. Actualizar datos mediante el pipeline.
2. Generar o recuperar la predicción de mañana.
3. Generar o recuperar la predicción semanal.
4. Limpiar predicciones antiguas.

Ejecutar desde TFM:

    python -u scripts/rutina_diaria.py

Prueba rápida sin descargar datos ni generar
la predicción semanal:

    python -u scripts/rutina_diaria.py --sin-pipeline --sin-semanal

No necesita que FastAPI ni React estén abiertos.
"""

import argparse
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
ML_SRC = ROOT / "ml-service" / "src"

sys.path.insert(0, str(ML_SRC))

from api import obtener_predicciones
from dashboard_api import prediccion_semanal
from limpieza_predicciones import limpiar_predicciones


def actualizar_datos():
    print("\n" + "=" * 55, flush=True)
    print("PASO 1 - ACTUALIZAR DATOS", flush=True)
    print("=" * 55, flush=True)

    comando = [
        sys.executable,
        "-u",
        str(ROOT / "scripts" / "pipeline.py"),
        "--sin-retencion",
    ]

    resultado = subprocess.run(
        comando,
        cwd=ROOT,
        check=False,
    )

    if resultado.returncode != 0:
        raise RuntimeError(
            "El pipeline ha fallado. "
            "No se generan nuevas predicciones."
        )

    print("Actualización completada.", flush=True)


def generar_prediccion_diaria():
    print("\n" + "=" * 55, flush=True)
    print("PASO 2 - PREDICCIÓN DIARIA", flush=True)
    print("=" * 55, flush=True)

    hoy = datetime.now(
        ZoneInfo("Europe/Madrid")
    ).date()

    manana = hoy + timedelta(days=1)

    print(
        f"Fecha objetivo UTC: {manana.isoformat()}",
        flush=True,
    )

    # Reutilizamos el mismo procedimiento
    # que utiliza el botón de FastAPI.
    #
    # Si ya existe un registro de mañana,
    # devuelve la predicción guardada.
    respuesta = obtener_predicciones(
        fecha=manana
    )

    cantidad = len(
        respuesta.get("predicciones", [])
    )

    if cantidad != 24:
        raise RuntimeError(
            f"Predicción diaria incompleta: "
            f"{cantidad}/24 horas."
        )

    print(
        f"Predicción diaria disponible: "
        f"{cantidad}/24 horas.",
        flush=True,
    )


def generar_prediccion_semanal():
    print("\n" + "=" * 55, flush=True)
    print("PASO 3 - PREDICCIÓN SEMANAL", flush=True)
    print("=" * 55, flush=True)

    # Esta función recupera la predicción
    # vigente si ya está guardada; en caso
    # contrario, intenta generarla.
    respuesta = prediccion_semanal()

    cantidad = len(
        respuesta.get("predicciones", [])
    )

    if cantidad != 168:
        raise RuntimeError(
            f"Predicción semanal incompleta: "
            f"{cantidad}/168 horas."
        )

    print(
        f"Predicción semanal disponible: "
        f"{cantidad}/168 horas.",
        flush=True,
    )


def ejecutar_limpieza():
    print("\n" + "=" * 55, flush=True)
    print("PASO 4 - LIMPIEZA DE ARCHIVOS", flush=True)
    print("=" * 55, flush=True)

    limpiar_predicciones(aplicar=True)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sin-pipeline",
        action="store_true",
        help="No descargar ni importar datos.",
    )

    parser.add_argument(
        "--sin-semanal",
        action="store_true",
        help="No generar predicción semanal.",
    )

    args = parser.parse_args()

    inicio = datetime.now(
        ZoneInfo("Europe/Madrid")
    )

    print("\n=== GRIDMIND AI - RUTINA DIARIA ===")
    print(
        f"Inicio: {inicio.isoformat(timespec='seconds')}",
        flush=True,
    )

    try:
        if args.sin_pipeline:
            print("\nPipeline omitido para esta ejecución.")
        else:
            actualizar_datos()

        generar_prediccion_diaria()

        if args.sin_semanal:
            print("\nPredicción semanal omitida.")
        else:
            generar_prediccion_semanal()

        ejecutar_limpieza()

    except Exception as exc:
        print(
            f"\nERROR EN RUTINA DIARIA: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return 1

    print("\n" + "=" * 55)
    print("RUTINA DIARIA COMPLETADA")
    print("=" * 55)

    return 0


if __name__ == "__main__":
    sys.exit(main())
