
#!/usr/bin/env python3
"""GridMind AI: actualización, auditoría, PostgreSQL y predicción diaria."""

import argparse
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ML_SRC = ROOT / "ml-service" / "src"
PREDICCIONES = ROOT / "ml-service" / "predictions" / "diario"

load_dotenv(ROOT / ".env")


def ejecutar(nombre, argumentos=None):
    comando = [sys.executable, "-u", str(SCRIPTS / nombre), *(argumentos or [])]
    print(f"\n{'=' * 60}\nEJECUTANDO: {nombre}\n{'=' * 60}", flush=True)
    inicio = time.monotonic()
    resultado = subprocess.run(comando, cwd=ROOT, check=False)

    if resultado.returncode != 0:
        raise RuntimeError(f"{nombre} terminó con código {resultado.returncode}")

    duracion = timedelta(seconds=int(time.monotonic() - inicio))
    print(f"COMPLETADO: {nombre} ({duracion})", flush=True)


def generar_prediccion_manana():
    """Genera o recupera la predicción inmutable de mañana."""
    manana = datetime.now(ZoneInfo("Europe/Madrid")).date() + timedelta(days=1)
    fecha = manana.isoformat()
    archivo = PREDICCIONES / f"prediccion_{fecha}.json"

    print(f"\n{'=' * 60}\nPREDICCIÓN AUTOMÁTICA: {fecha}\n{'=' * 60}", flush=True)

    # La predicción existente nunca se regenera.
    if archivo.is_file():
        print(f"Predicción ya guardada: {archivo.name}", flush=True)
        print("Se conserva la versión original.", flush=True)
        return

    # Llamamos a la función Python directamente, sin depender de
    # que predecir.py admita el argumento de consola --fecha.
    codigo = (
        "import sys; "
        "from datetime import date; "
        "from predecir import predecir; "
        "predecir(date.fromisoformat(sys.argv[1]))"
    )
    resultado = subprocess.run(
        [sys.executable, "-u", "-c", codigo, fecha],
        cwd=ML_SRC,
        check=False,
    )

    if resultado.returncode != 0:
        raise RuntimeError(f"Falló la predicción Ridge del {fecha}")

    if not archivo.is_file():
        raise RuntimeError(f"Ridge terminó, pero no creó el archivo: {archivo}")

    print(f"Predicción de mañana guardada: {archivo}", flush=True)


def limpiar_predicciones():
    """Aplica las reglas de retención sin tocar los informes demo."""
    script = ML_SRC / "limpieza_predicciones.py"
    print(f"\n{'=' * 60}\nLIMPIEZA DE PREDICCIONES\n{'=' * 60}", flush=True)
    resultado = subprocess.run(
        [sys.executable, "-u", str(script), "--aplicar"],
        cwd=ROOT,
        check=False,
    )

    if resultado.returncode != 0:
        raise RuntimeError("Falló la limpieza de predicciones")


def main():
    parser = argparse.ArgumentParser(description="Pipeline completo de GridMind AI")
    parser.add_argument("--sin-actualizar", action="store_true", help="No consulta e·sios")
    parser.add_argument("--sin-auditar", action="store_true", help="No ejecuta la auditoría")
    parser.add_argument("--sin-limpiar", action="store_true", help="No regenera Silver")
    parser.add_argument("--sin-postgres", action="store_true", help="No importa a PostgreSQL")
    parser.add_argument("--sin-prediccion", action="store_true", help="No genera la predicción de mañana")
    parser.add_argument("--unificar", action="store_true", help="Regenera CSV unificados")
    parser.add_argument("--forzar-postgres", action="store_true", help="Reimporta CSV")
    parser.add_argument("--sin-retencion", action="store_true", help="No elimina meses antiguos de PostgreSQL")
    args = parser.parse_args()

    inicio = datetime.now()
    print("\n=== GRIDMIND AI - PIPELINE ===", flush=True)
    print(f"Inicio: {inicio.isoformat(timespec='seconds')}", flush=True)

    try:
        if not args.sin_actualizar:
            ejecutar("actualizar_datos.py", ["--refrescar-meses", "2", "--sin-unificar"])
        else:
            print("\nOMITIDO: actualización de e·sios", flush=True)

        if not args.sin_auditar:
            ejecutar("auditar_datos.py")
        else:
            print("\nOMITIDO: auditoría", flush=True)

        if args.unificar:
            ejecutar("unir_indicadores.py")

        if not args.sin_limpiar:
            ejecutar("limpiar_datos.py")
        else:
            print("\nOMITIDO: limpieza Silver", flush=True)

        if not args.sin_postgres:
            parametros = ["--forzar"] if args.forzar_postgres else []
            if not args.sin_retencion:
                parametros.append("--retencion")
            ejecutar("importar_postgres.py", parametros)
        else:
            print("\nOMITIDO: importación PostgreSQL", flush=True)

        if not args.sin_prediccion:
            generar_prediccion_manana()
        else:
            print("\nOMITIDO: predicción de mañana", flush=True)

        limpiar_predicciones()

    except (RuntimeError, KeyboardInterrupt) as error:
        print(f"\nPIPELINE INTERRUMPIDO: {error}", file=sys.stderr, flush=True)
        sys.exit(1)

    fin = datetime.now()
    print(f"\n{'=' * 60}\nPIPELINE COMPLETADO\n{'=' * 60}", flush=True)
    print(f"Finalizado: {fin.isoformat(timespec='seconds')}", flush=True)
    print(f"Duración: {fin - inicio}", flush=True)


if __name__ == "__main__":
    main()
