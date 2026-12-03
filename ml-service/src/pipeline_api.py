
"""
GridMind AI - Control local del pipeline.

Ejecuta actualización e·sios, PostgreSQL, predicción Ridge
de mañana y limpieza de predicciones.

Uso exclusivo desde el frontend local.
No exponer directamente a Internet.
"""

import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "pipeline.py"
LOG_DIR = ROOT / "data" / "processed" / "reports"
LOG_PATH = LOG_DIR / "pipeline_web.log"

ORIGENES_PERMITIDOS = {
    "http://localhost:5173",
    "http://127.0.0.1:5173",
}

router = APIRouter(prefix="/sistema", tags=["Sistema local"])
lock = threading.Lock()

estado = {
    "ejecutando": False,
    "resultado": "sin_ejecuciones",
    "inicio_utc": None,
    "fin_utc": None,
    "codigo_salida": None,
    "mensaje": "Sistema preparado para actualizar datos y predicciones.",
}


def ahora():
    return datetime.now(timezone.utc).isoformat()


def comprobar_local(request: Request, escritura=False):
    """Restringe las operaciones administrativas a localhost."""
    cliente = request.client.host if request.client else ""

    if cliente not in {"127.0.0.1", "::1"}:
        raise HTTPException(
            status_code=403,
            detail="Operacion disponible solo en localhost.",
        )

    if escritura:
        origen = request.headers.get("origin")
        if origen not in ORIGENES_PERMITIDOS:
            raise HTTPException(
                status_code=403,
                detail="Origen de la peticion no autorizado.",
            )


def ejecutar_pipeline():
    """Ejecuta el pipeline sin bloquear FastAPI y guarda su log."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)

        comando = [
            sys.executable,
            "-u",
            str(SCRIPT),
            "--sin-retencion",
        ]

        with LOG_PATH.open("w", encoding="utf-8", errors="replace") as log:
            resultado = subprocess.run(
                comando,
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )

        correcto = resultado.returncode == 0

        with lock:
            estado["codigo_salida"] = resultado.returncode
            estado["resultado"] = "completado" if correcto else "error"
            estado["mensaje"] = (
                "Actualizacion completada. Datos importados, "
                "prediccion de mañana preparada y limpieza aplicada."
                if correcto
                else "El pipeline ha fallado. Revisa pipeline_web.log."
            )

    except Exception:
        with lock:
            estado["resultado"] = "error"
            estado["codigo_salida"] = -1
            estado["mensaje"] = (
                "No fue posible ejecutar el pipeline. "
                "Revisa los registros del servidor."
            )

    finally:
        with lock:
            estado["ejecutando"] = False
            estado["fin_utc"] = ahora()


@router.get("/pipeline/estado")
def consultar_estado(request: Request):
    comprobar_local(request)
    with lock:
        return estado.copy()


@router.post("/pipeline")
def iniciar_pipeline(request: Request):
    comprobar_local(request, escritura=True)

    if not SCRIPT.is_file():
        raise HTTPException(
            status_code=503,
            detail="No existe scripts/pipeline.py.",
        )

    with lock:
        if estado["ejecutando"]:
            raise HTTPException(
                status_code=409,
                detail="El pipeline ya se esta ejecutando.",
            )

        estado.update({
            "ejecutando": True,
            "resultado": "ejecutando",
            "inicio_utc": ahora(),
            "fin_utc": None,
            "codigo_salida": None,
            "mensaje": (
                "Actualizando e·sios y PostgreSQL. "
                "Al terminar se preparara la prediccion Ridge de mañana."
            ),
        })

        hilo = threading.Thread(target=ejecutar_pipeline, daemon=True)
        hilo.start()
        return estado.copy()
