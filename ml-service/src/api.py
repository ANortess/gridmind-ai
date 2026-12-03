
"""
GridMind AI - API experimental de prediccion.

Ejecutar desde la raiz TFM:

python -m uvicorn api:app --app-dir ml-service/src --reload

Documentacion:
http://127.0.0.1:8000/docs
"""

from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import json
from predecir import MODEL_PATH, ROOT, predecir
from indicadores_api import router as indicadores_router

from datetime import timedelta
from zoneinfo import ZoneInfo

from pipeline_api import router as pipeline_router
from dashboard_api import router as dashboard_router
from geografia_api import router as geografia_router
from agente_api import router as agente_router

app = FastAPI(
    title="GridMind AI API",
    description=(
        "API experimental para consultar predicciones "
        "horarias del precio SPOT español."
    ),
    version="0.1.0",
)

app.include_router(geografia_router)
app.include_router(agente_router)
app.include_router(dashboard_router)
app.include_router(pipeline_router)
app.include_router(indicadores_router)

# Desarrollo local: React con Vite.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
def inicio():
    return {
        "proyecto": "GridMind AI",
        "version": "0.1.0",
        "estado": "experimental",
        "documentacion": "/docs",
        "endpoints": [
            "/health",
            "/predicciones?fecha=2026-11-21",
        ],
    }


@app.get("/health")
def health():
    """
    Comprueba que la API responde y existe el artefacto
    del modelo. No garantiza conexion a PostgreSQL.
    """
    existe_modelo = MODEL_PATH.is_file()

    return JSONResponse(
        status_code=200 if existe_modelo else 503,
        content={
            "servicio": "gridmind-ml-api",
            "estado": (
                "disponible"
                if existe_modelo
                else "modelo_no_disponible"
            ),
            "modelo_en_disco": existe_modelo,
            "base_datos": "no_verificada",
            "version": "0.1.0",
        },
    )


@app.get("/predicciones")
def obtener_predicciones(
    fecha: date = Query(
        ...,
        description="Dia objetivo UTC en formato YYYY-MM-DD",
    ),
):
    """
    Devuelve las 24 predicciones Ridge de un dia UTC.

    - Si la prediccion existe, reutiliza la original.
    - Si no existe, la genera y guarda en predictions/diario.
    - Nunca crea una segunda copia en registro/diario.
    - No sobrescribe predicciones anteriores.
    """

    if not MODEL_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail="No existe el modelo entrenado en el servidor.",
        )

    try:
        # predecir() ya comprueba si el JSON existe.
        # Si existe, recupera los valores originales.
        resultado = predecir(fecha)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "No fue posible obtener las predicciones. "
                "Revisa los registros del servidor."
            ),
        ) from exc

    predicciones = []

    for fila in resultado.itertuples(index=False):
        predicciones.append({
            "fecha_hora_utc": (
                fila.fecha_hora_utc.isoformat()
            ),
            "precio_estimado_eur_mwh": round(
                float(fila.precio_estimado_eur_mwh),
                4,
            ),
        })

    if len(predicciones) != 24:
        raise HTTPException(
            status_code=422,
            detail="La prediccion no contiene 24 horas.",
        )

    precios = [
        punto["precio_estimado_eur_mwh"]
        for punto in predicciones
    ]

    fecha_emision_simulada = (
        datetime(
            fecha.year,
            fecha.month,
            fecha.day,
            tzinfo=timezone.utc,
        )
        - timedelta(days=1)
    )

    # Recuperamos metadatos de la prediccion original.
    # No modificamos su fecha de registro.
    archivo_json = (
        ROOT
        / "ml-service"
        / "predictions"
        / "diario"
        / f"prediccion_{fecha.isoformat()}.json"
    )

    fecha_registro_utc = None

    if archivo_json.is_file():
        try:
            with archivo_json.open(
                "r",
                encoding="utf-8",
            ) as archivo:
                contenido = json.load(archivo)

            fecha_registro_utc = contenido.get(
                "fecha_registro_utc"
            )

        except (OSError, ValueError):
            pass

    return {
        "proyecto": "GridMind AI",
        "estado": "experimental",
        "modelo": "Ridge Regression",
        "fecha_objetivo_utc": fecha.isoformat(),
        "fecha_emision_simulada_utc": (
            fecha_emision_simulada.isoformat()
        ),
        "fecha_registro_utc": fecha_registro_utc,
        "zona_horaria": "UTC",
        "unidad": "EUR/MWh",
        "total_predicciones": len(predicciones),
        "resumen": {
            "precio_medio": round(
                sum(precios) / len(precios), 2
            ),
            "precio_minimo": round(
                min(precios), 2
            ),
            "precio_maximo": round(
                max(precios), 2
            ),
        },
        "predicciones": predicciones,
        "advertencia": (
            "Prediccion experimental, no operativa. "
            "La fecha de emision simulada no equivale "
            "a la fecha real de generacion. "
            "Los precios reales pueden diferir."
        ),
    }




@app.get("/predicciones/manana")
def predecir_manana():
    """
    Selecciona automaticamente el siguiente dia
    del calendario de España y devuelve las
    24 horas UTC correspondientes a esa fecha.

    Reutiliza el endpoint de prediccion existente.
    """

    hoy_espana = datetime.now(
        ZoneInfo("Europe/Madrid")
    ).date()

    manana = hoy_espana + timedelta(days=1)

    return obtener_predicciones(fecha=manana)
