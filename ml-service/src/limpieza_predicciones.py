
"""
GridMind AI - Limpieza de predicciones.

Reglas:
- Maximo 7 predicciones por carpeta.
- Maximo 7 dias de antiguedad del archivo.
- CSV y JSON diarios se cuentan como una prediccion.
- Nunca se modifica ml-service/reports/demo.

Ejecutar:
    python -u ml-service/src/limpieza_predicciones.py
    python -u ml-service/src/limpieza_predicciones.py --aplicar
"""

import argparse
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

BASE = ROOT / "ml-service" / "predictions"

MAX_PREDICCIONES = 7
MAX_DIAS = 7

CARPETAS = {
    "DIARIO": (
        BASE / "diario",
        re.compile(
            r"prediccion_(\d{4}-\d{2}-\d{2})\.(csv|json)"
        ),
    ),
    "SEMANAL": (
        BASE / "semanal",
        re.compile(
            r"prediccion_semanal_(\d{4}-\d{2}-\d{2})\.(csv|json)"
        ),
    ),
}


def limpiar_predicciones(aplicar=False):
    ahora = datetime.now(timezone.utc)
    limite = ahora - timedelta(days=MAX_DIAS)

    total_revisados = 0
    total_eliminados = 0
    total_predicciones = 0

    print("\n=== GRIDMIND AI - LIMPIEZA ===")
    print(f"Maximo por carpeta: {MAX_PREDICCIONES}")
    print(f"Antiguedad maxima: {MAX_DIAS} dias")
    print(
        "Modo:",
        "BORRADO" if aplicar else "SIMULACION",
    )

    for nombre, (carpeta, patron) in CARPETAS.items():
        carpeta.mkdir(
            parents=True,
            exist_ok=True,
        )

        grupos = defaultdict(list)

        for archivo in carpeta.iterdir():
            if not archivo.is_file():
                continue

            coincidencia = patron.fullmatch(
                archivo.name
            )

            if coincidencia is None:
                continue

            fecha = coincidencia.group(1)

            # Ignorar nombres con fechas imposibles.
            try:
                datetime.strptime(
                    fecha,
                    "%Y-%m-%d",
                )
            except ValueError:
                continue

            grupos[fecha].append(archivo)

        # Las fechas mas recientes se conservan primero.
        fechas = sorted(
            grupos.keys(),
            reverse=True,
        )

        conservar = set(
            fechas[:MAX_PREDICCIONES]
        )

        total_predicciones += len(fechas)

        print(f"\n--- {nombre} ---")
        print(
            f"Predicciones encontradas: {len(fechas)}"
        )

        for fecha in fechas:
            archivos = grupos[fecha]
            total_revisados += len(archivos)

            # La antiguedad se mide con el archivo
            # mas recientemente modificado del grupo.
            ultima_modificacion = max(
                datetime.fromtimestamp(
                    archivo.stat().st_mtime,
                    tz=timezone.utc,
                )
                for archivo in archivos
            )

            demasiado_antigua = (
                ultima_modificacion < limite
            )

            fuera_del_limite = (
                fecha not in conservar
            )

            if not (
                demasiado_antigua
                or fuera_del_limite
            ):
                continue

            motivos = []

            if demasiado_antigua:
                motivos.append("mas de 7 dias")

            if fuera_del_limite:
                motivos.append("supera el maximo de 7")

            accion = (
                "ELIMINAR"
                if aplicar
                else "SE ELIMINARIA"
            )

            print(
                f"{accion}: {fecha} "
                f"({', '.join(motivos)})"
            )

            for archivo in archivos:
                if aplicar:
                    archivo.unlink()
                    total_eliminados += 1

                print(f"  - {archivo.name}")

        if aplicar:
            print("Limpieza aplicada.")
        else:
            fechas_vigentes = 0

            for fecha in fechas:
                archivos = grupos[fecha]

                ultima_modificacion = max(
                    datetime.fromtimestamp(
                        archivo.stat().st_mtime,
                        tz=timezone.utc,
                    )
                    for archivo in archivos
                )

                if (
                    fecha in conservar
                    and ultima_modificacion >= limite
                ):
                    fechas_vigentes += 1

            print(
                f"Predicciones que se conservarían: "
                f"{fechas_vigentes}"
            )

    print("\n--- RESUMEN ---")
    print(
        f"Predicciones revisadas: {total_predicciones}"
    )
    print(
        f"Archivos revisados: {total_revisados}"
    )
    print(
        f"Archivos eliminados: {total_eliminados}"
    )

    if not aplicar:
        print(
            "Simulacion completada: "
            "no se ha borrado ningun archivo."
        )

    print(
        "Protegido: ml-service/reports/demo/"
    )

    return {
        "predicciones": total_predicciones,
        "archivos_revisados": total_revisados,
        "archivos_eliminados": total_eliminados,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--aplicar",
        action="store_true",
    )

    argumentos = parser.parse_args()

    limpiar_predicciones(
        aplicar=argumentos.aplicar
    )
