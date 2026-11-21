
#!/usr/bin/env python3
"""GridMind AI: pipeline de actualización, auditoría, limpieza e importación."""

import argparse
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")


def ejecutar(nombre, argumentos=None):
    argumentos = argumentos or []
    comando = [sys.executable, "-u", str(SCRIPTS / nombre), *argumentos]

    print(f"\n{'=' * 60}", flush=True)
    print(f"EJECUTANDO: {nombre}", flush=True)
    print(f"{'=' * 60}", flush=True)

    inicio = time.monotonic()
    resultado = subprocess.run(comando, cwd=ROOT)
    duracion = timedelta(seconds=int(time.monotonic() - inicio))

    if resultado.returncode != 0:
        raise RuntimeError(f"{nombre} terminó con código {resultado.returncode}")

    print(f"\nCOMPLETADO: {nombre} ({duracion})", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Pipeline completo de GridMind AI")
    parser.add_argument("--sin-actualizar", action="store_true", help="No consulta la API e·sios")
    parser.add_argument("--sin-auditar", action="store_true", help="No ejecuta la auditoría")
    parser.add_argument("--sin-limpiar", action="store_true", help="No vuelve a generar Silver")
    parser.add_argument("--sin-postgres", action="store_true", help="No importa Silver a PostgreSQL")
    parser.add_argument("--unificar", action="store_true", help="Regenera los CSV unificados")
    parser.add_argument("--forzar-postgres", action="store_true", help="Reimporta CSV ya registrados")
    parser.add_argument("--sin-retencion", action="store_true", help="No elimina meses antiguos de PostgreSQL")
    args = parser.parse_args()

    inicio = datetime.now()
    print("\n=== GRIDMIND AI - PIPELINE ===", flush=True)
    print(f"Inicio: {inicio.isoformat(timespec='seconds')}", flush=True)

    try:
        if not args.sin_actualizar:
            ejecutar("actualizar_datos.py", ["--refrescar-meses", "2", "--sin-unificar"])
        else:
            print("\nOMITIDO: actualización de e·sios")

        if not args.sin_auditar:
            ejecutar("auditar_datos.py")
        else:
            print("\nOMITIDO: auditoría")

        if args.unificar:
            ejecutar("unir_indicadores.py")

        if not args.sin_limpiar:
            ejecutar("limpiar_datos.py")
        else:
            print("\nOMITIDO: limpieza Silver")

        if not args.sin_postgres:
            parametros = ["--forzar"] if args.forzar_postgres else []
            if not args.sin_retencion:
                parametros.append("--retencion")
            ejecutar("importar_postgres.py", parametros)
        else:
            print("\nOMITIDO: importación PostgreSQL")

    except (RuntimeError, KeyboardInterrupt) as error:
        print(f"\nPIPELINE INTERRUMPIDO: {error}", file=sys.stderr)
        sys.exit(1)

    fin = datetime.now()
    print(f"\n{'=' * 60}")
    print("PIPELINE COMPLETADO")
    print(f"{'=' * 60}")
    print(f"Finalizado: {fin.isoformat(timespec='seconds')}")
    print(f"Duración: {fin - inicio}")


if __name__ == "__main__":
    main()
