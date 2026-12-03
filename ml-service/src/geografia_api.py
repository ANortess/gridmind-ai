
# ============================================================
# COMPARACION TERRITORIAL DE GENERACION MEDIDA
# ============================================================
import json
from pathlib import Path
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from predecir import conectar_postgres


INDICADORES_GENERACION = {
    10037: "Generación eólica medida",
    10043: "Generación total medida",
}


ROOT = Path(__file__).resolve().parents[2]
METADATOS_GENERACION = ROOT / "data" / "processed" / "reports" / "metadatos_generacion.json"



def obtener_nombres_generacion(indicador_id):
    """Nombres oficiales de zonas a partir de los metadatos guardados."""
    if not METADATOS_GENERACION.is_file():
        return {}

    try:
        with METADATOS_GENERACION.open("r", encoding="utf-8") as archivo:
            contenido = json.load(archivo)

        nombres = {}

        # Primero recuperamos todos los nombres oficiales
        # disponibles en los indicadores de generación.
        for clave in ("10043", "10037"):
            for zona in contenido.get(clave, {}).get("zonas", []):
                if zona.get("geo_id") is not None and zona.get("geo_name"):
                    nombres[int(zona["geo_id"])] = zona["geo_name"]

        # Priorizamos los metadatos del indicador solicitado.
        for zona in contenido.get(str(indicador_id), {}).get("zonas", []):
            if zona.get("geo_id") is not None and zona.get("geo_name"):
                nombres[int(zona["geo_id"])] = zona["geo_name"]

        return nombres

    except (OSError, ValueError, TypeError, KeyError):
        return {}



router = APIRouter(
    prefix="/geografia",
    tags=["Geografía energética"],
)

def fecha_iso(fecha):
    if fecha is None:
        return None

    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)

    return fecha.astimezone(timezone.utc).isoformat()

@router.get("/generacion/zonas")
def zonas_generacion(
    indicador_id: int = Query(10037),
):
    """
    Lista zonas almacenadas y su última medición.
    No inventa nombres geográficos.
    """
    if indicador_id not in INDICADORES_GENERACION:
        raise HTTPException(
            400,
            "Indicador de generación no admitido."
        )

    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        geo_id,
                        MAX(fecha_utc),
                        COUNT(*)
                    FROM public.mediciones
                    WHERE indicator_id = %s
                    GROUP BY geo_id
                    ORDER BY MAX(fecha_utc) DESC, geo_id
                    """,
                    (indicador_id,),
                )
                filas = cursor.fetchall()
    except Exception as exc:
        raise HTTPException(
            503,
            "No se pudieron consultar las zonas."
        ) from exc
    nombres = obtener_nombres_generacion(indicador_id)
    return {
        "indicador_id": indicador_id,
        "nombre_indicador": INDICADORES_GENERACION[indicador_id],
        "zonas": [
            {
                "geo_id": int(geo_id),
                "nombre": nombres.get(int(geo_id)),
                "ultima_medicion_utc": fecha_iso(ultima),
                "numero_observaciones": int(total),
            }
            for geo_id, ultima, total in filas
        ],
        "nota": (
            "Los nombres proceden de los metadatos oficiales "
            "de e-sios cuando están disponibles."
        ),
    }


@router.get("/generacion/comparacion")
def comparacion_generacion(
    indicador_id: int = Query(10037),
    geo_ids: list[int] = Query(...),
    dias: int = Query(7, ge=1, le=30),
):
    """
    Compara entre 2 y 3 zonas del mismo indicador.

    Usa las mismas horas UTC para todas las zonas.
    Los valores representan medias de observaciones
    dentro de cada hora; la unidad está pendiente
    de validación.
    """

    if indicador_id not in INDICADORES_GENERACION:
        raise HTTPException(
            400,
            "Indicador de generación no admitido."
        )

    ids = list(dict.fromkeys(geo_ids))

    if not 2 <= len(ids) <= 3:
        raise HTTPException(
            400,
            "Selecciona entre 2 y 3 zonas diferentes."
        )

    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT geo_id, MAX(fecha_utc)
                    FROM public.mediciones
                    WHERE indicator_id = %s
                      AND geo_id = ANY(%s)
                    GROUP BY geo_id
                    """,
                    (indicador_id, ids),
                )

                ultimas = {
                    int(geo_id): fecha
                    for geo_id, fecha in cursor.fetchall()
                }

                if any(geo not in ultimas for geo in ids):
                    raise HTTPException(
                        404,
                        "Alguna zona no tiene datos disponibles."
                    )

                ultima_comun = min(ultimas.values())

                if ultima_comun.tzinfo is None:
                    ultima_comun = ultima_comun.replace(
                        tzinfo=timezone.utc
                    )

                inicio_dia = (
                    ultima_comun.date()
                    - timedelta(days=dias - 1)
                )

                desde = datetime.combine(
                    inicio_dia,
                    datetime.min.time(),
                    tzinfo=timezone.utc,
                )

                cursor.execute(
                    """
                    SELECT
                        geo_id,
                        date_trunc(
                            'hour', fecha_utc
                        ) AS hora_utc,
                        AVG(valor) AS valor_medio
                    FROM public.mediciones
                    WHERE indicator_id = %s
                      AND geo_id = ANY(%s)
                      AND fecha_utc >= %s
                      AND fecha_utc <= %s
                      AND valor IS NOT NULL
                    GROUP BY geo_id, hora_utc
                    ORDER BY hora_utc, geo_id
                    """,
                    (
                        indicador_id,
                        ids,
                        desde,
                        ultima_comun,
                    ),
                )

                filas = cursor.fetchall()

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            503,
            "No se pudo consultar la generación."
        ) from exc

    por_hora = defaultdict(dict)

    for geo_id, hora, valor in filas:
        por_hora[hora][int(geo_id)] = float(valor)

    horas_comunes = sorted(
        hora
        for hora, valores in por_hora.items()
        if all(geo in valores for geo in ids)
    )

    serie = [
        {
            "fecha_utc": fecha_iso(hora),
            **{
                str(geo): round(por_hora[hora][geo], 4)
                for geo in ids
            },
        }
        for hora in horas_comunes
    ]

    resumen = []

    for geo in ids:
        valores = [
            por_hora[hora][geo]
            for hora in horas_comunes
        ]

        if valores:
            resumen.append({
                "geo_id": geo,
                "valor_medio": round(
                    sum(valores) / len(valores), 2
                ),
                "valor_minimo": round(min(valores), 2),
                "valor_maximo": round(max(valores), 2),
                "horas_comparadas": len(valores),
                "ultima_medicion_utc": fecha_iso(
                    ultimas[geo]
                ),
            })

    return {
        "indicador_id": indicador_id,
        "nombre_indicador": INDICADORES_GENERACION[indicador_id],
        "unidad": None,
        "agregacion": "media_observaciones_por_hora",
        "dias_solicitados": dias,
        "total_horas_comunes": len(horas_comunes),
        "desde_utc": fecha_iso(desde),
        "hasta_utc": (
            fecha_iso(horas_comunes[-1])
            if horas_comunes
            else None
        ),
        "resumen": resumen,
        "serie": serie,
        "nota": (
            "Valores históricos de generación medida. "
            "La publicación puede ser mensual y diferida. "
            "No son datos en tiempo real. "
            "Unidad física pendiente de verificar."
        ),
    }

# ============================================================
# COMPARACION DE PRECIOS SPOT ENTRE PAISES
# ============================================================

PAISES_SPOT = {
    1: "Portugal",
    2: "Francia",
    3: "España",
    8826: "Alemania",
    8827: "Bélgica",
    8828: "Países Bajos",
}


@router.get("/comparacion")
def comparacion_precios(
    geo_ids: list[int] = Query(default=[3, 1, 2]),
    dias: int = Query(default=7, ge=1, le=30),
):
    """
    Compara precios SPOT del indicador 600
    utilizando las mismas horas UTC.
    """

    ids = list(dict.fromkeys(geo_ids))

    if not ids:
        raise HTTPException(
            status_code=400,
            detail="Selecciona al menos un país.",
        )

    invalidos = [
        geo for geo in ids
        if geo not in PAISES_SPOT
    ]

    if invalidos:
        raise HTTPException(
            status_code=400,
            detail=f"Geo ID no admitidos: {invalidos}",
        )

    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT geo_id, MAX(fecha_utc)
                    FROM public.mediciones
                    WHERE indicator_id = 600
                      AND geo_id = ANY(%s)
                    GROUP BY geo_id
                    """,
                    (ids,),
                )

                ultimas = {
                    int(geo): fecha
                    for geo, fecha in cursor.fetchall()
                }

                if any(geo not in ultimas for geo in ids):
                    raise HTTPException(
                        status_code=404,
                        detail="Algún país no tiene precios disponibles.",
                    )

                ultima_comun = min(ultimas.values())

                if ultima_comun.tzinfo is None:
                    ultima_comun = ultima_comun.replace(
                        tzinfo=timezone.utc
                    )

                inicio = (
                    ultima_comun.date()
                    - timedelta(days=dias - 1)
                )

                desde = datetime.combine(
                    inicio,
                    datetime.min.time(),
                    tzinfo=timezone.utc,
                )

                cursor.execute(
                    """
                    SELECT
                        geo_id,
                        date_trunc('hour', fecha_utc) AS hora_utc,
                        AVG(valor) AS precio
                    FROM public.mediciones
                    WHERE indicator_id = 600
                      AND geo_id = ANY(%s)
                      AND fecha_utc >= %s
                      AND fecha_utc <= %s
                      AND valor IS NOT NULL
                    GROUP BY geo_id, hora_utc
                    ORDER BY hora_utc, geo_id
                    """,
                    (ids, desde, ultima_comun),
                )

                filas = cursor.fetchall()

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="No se pudieron consultar los precios.",
        ) from exc

    por_hora = defaultdict(dict)

    for geo, hora, precio in filas:
        por_hora[hora][int(geo)] = float(precio)

    horas_comunes = sorted(
        hora
        for hora, valores in por_hora.items()
        if all(geo in valores for geo in ids)
    )

    serie = [
        {
            "fecha_utc": fecha_iso(hora),
            **{
                str(geo): round(por_hora[hora][geo], 4)
                for geo in ids
            },
        }
        for hora in horas_comunes
    ]

    resumen = []

    for geo in ids:
        valores = [
            por_hora[hora][geo]
            for hora in horas_comunes
        ]

        if valores:
            resumen.append({
                "geo_id": geo,
                "pais": PAISES_SPOT[geo],
                "precio_medio": round(
                    sum(valores) / len(valores), 2
                ),
                "precio_minimo": round(min(valores), 2),
                "precio_maximo": round(max(valores), 2),
                "horas_comparadas": len(valores),
            })

    return {
        "indicador_id": 600,
        "unidad": "EUR/MWh",
        "dias_solicitados": dias,
        "total_horas_comunes": len(horas_comunes),
        "desde_utc": fecha_iso(desde),
        "hasta_utc": (
            fecha_iso(horas_comunes[-1])
            if horas_comunes
            else None
        ),
        "resumen": resumen,
        "serie": serie,
        "nota": (
            "Comparación de precios SPOT calculada "
            "sobre las mismas horas UTC."
        ),
    }
