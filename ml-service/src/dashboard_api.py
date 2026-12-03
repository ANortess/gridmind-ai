"""GridMind AI: resumen de mercado y predicción semanal.
Añadir en api.py:
    from dashboard_api import router as dashboard_router
    app.include_router(dashboard_router)

Se apoya en el modelo_semanal.py existente y en la tabla public.mediciones.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from contextlib import closing
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from predecir import ROOT, conectar_postgres
from modelo_semanal import predecir_semana
import json

router = APIRouter(tags=["Dashboard"])
INDICADORES = (600, 544, 1293, 542, 12, 14, 1, 4, 9, 25, 10037, 10043)

UNIDADES_INDICADORES = {
    600: "EUR/MWh",
    544: "MW",
    1293: "MW",
}


def _fecha_utc(valor):
    if valor is None:
        return None
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc).isoformat()


@router.get("/dashboard/resumen")
def resumen_mercado(dias: int = Query(7, ge=1, le=30)):
    """KPI y gráficos del SPOT de España (indicador 600, geo 3).
    Son medias de observaciones publicadas, NO predicciones.
    """
    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cur:
                cur.execute(
                    """SELECT MAX(fecha_utc) FROM public.mediciones
                       WHERE indicator_id = 600 AND geo_id = 3"""
                )
                ultima = cur.fetchone()[0]
                if ultima is None:
                    raise HTTPException(404, "No hay precios SPOT disponibles.")
                if ultima.tzinfo is None:
                    ultima = ultima.replace(tzinfo=timezone.utc)
                # Datos desde el comienzo del primer día solicitado, hasta el
                # último registro real; pueden incluir días parciales.
                desde = ultima.date() - timedelta(days=dias - 1)
                cur.execute(
                    """SELECT fecha_utc, valor
                       FROM public.mediciones
                       WHERE indicator_id = 600 AND geo_id = 3
                         AND fecha_utc >= %s AND fecha_utc <= %s
                       ORDER BY fecha_utc""",
                    (datetime.combine(desde, datetime.min.time(), timezone.utc), ultima),
                )
                filas = cur.fetchall()
                cur.execute(
                    """SELECT indicator_id, MAX(fecha_utc)
                       FROM public.mediciones
                       WHERE indicator_id = ANY(%s)
                       GROUP BY indicator_id""",
                    (list(INDICADORES),),
                )
                fechas = {int(i): _fecha_utc(t) for i, t in cur.fetchall()}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "No se pudo consultar PostgreSQL.") from exc

    puntos = [{"fecha_utc": _fecha_utc(fecha), "valor": float(valor)}
              for fecha, valor in filas if valor is not None]
    diarios = {}
    for p in puntos:
        dia = p["fecha_utc"][:10]
        acumulado = diarios.setdefault(dia, {"fecha": dia, "suma": 0.0, "n": 0})
        acumulado["suma"] += p["valor"]
        acumulado["n"] += 1
    serie_diaria = [
        {"fecha": k, "precio_medio": round(v["suma"] / v["n"], 2),
         "mediciones": v["n"]}
        for k, v in sorted(diarios.items())
    ]
    valores = [p["valor"] for p in puntos]
    return {
        "unidad": "EUR/MWh", "indicador_id": 600, "geo_id": 3,
        "dias_solicitados": dias,
        "ultima_medicion_utc": _fecha_utc(ultima),
        "nota": "La última fecha puede ser parcial. Valores reales de e·sios, no predicciones.",
        "kpis": {
            "precio_medio": round(sum(valores) / len(valores), 2) if valores else None,
            "precio_minimo": round(min(valores), 2) if valores else None,
            "precio_maximo": round(max(valores), 2) if valores else None,
            "numero_mediciones": len(valores),
            "indicadores_con_datos": len(fechas),
        },
        "serie": puntos,
        "serie_diaria": serie_diaria,
        "fechas_indicadores": [
            {"id": i, "ultima_medicion_utc": fechas.get(i)} for i in INDICADORES
        ],
    }


@router.get("/predicciones/semana")
def prediccion_semanal():
    """Sirve el JSON vigente; regenera cuando cambia el día de emisión.
    No entrena modelos ni inventa pronósticos.
    """
    hoy = datetime.now(ZoneInfo("Europe/Madrid")).date()
    objetivo = hoy + timedelta(days=1)
    ruta = (Path(ROOT) / "ml-service" / "predictions" / "semanal" /
            f"prediccion_semanal_{objetivo.isoformat()}.json")
    if ruta.is_file():
        try:
            with ruta.open(encoding="utf-8") as f:
                datos = json.load(f)
            if (datos.get("primer_dia_utc") == objetivo.isoformat()
                    and len(datos.get("predicciones", [])) == 168):
                return datos
        except (OSError, ValueError, TypeError):
            pass
    # El script semanal original usa fecha UTC, mientras esta ruta utiliza
    # Madrid; cerca de medianoche ambas fechas pueden diferir. No devolver
    # una predicción fechada para un día distinto.
    if datetime.now(timezone.utc).date() != hoy:
        raise HTTPException(409, "Fecha local/UTC distinta; generar manualmente una previsión para mañana.")
    try:
        datos = predecir_semana()
        if datos.get("primer_dia_utc") != objetivo.isoformat():
            raise HTTPException(409, "La previsión generada no corresponde a mañana.")
        return datos
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            503,
            "No se pudo generar la previsión semanal. Comprueba los siete modelos y el histórico actualizado."
        ) from exc



from datetime import date, time


@router.get("/dashboard/serie-horaria")
def obtener_serie_horaria(
    indicador_id: int = Query(...),
    geo_id: int = Query(...),
    desde: date = Query(...),
    hasta: date = Query(...),
):
    """
    Devuelve valores medios agrupados por hora UTC.

    Los datos originales permanecen intactos
    en PostgreSQL.

    Máximo: 31 días por consulta.
    """

    if indicador_id not in INDICADORES:
        raise HTTPException(
            status_code=404,
            detail="Indicador no disponible.",
        )

    if hasta < desde:
        raise HTTPException(
            status_code=400,
            detail="La fecha final debe ser posterior a la inicial.",
        )

    dias = (hasta - desde).days + 1

    if dias > 31:
        raise HTTPException(
            status_code=400,
            detail="El periodo máximo es de 31 días.",
        )

    fecha_inicio = datetime.combine(
        desde,
        time.min,
        timezone.utc,
    )

    fecha_fin = datetime.combine(
        hasta + timedelta(days=1),
        time.min,
        timezone.utc,
    )

    consulta = """
        SELECT
            date_trunc('hour', fecha_utc) AS hora_utc,
            AVG(valor) AS valor_medio,
            COUNT(*) AS observaciones
        FROM public.mediciones
        WHERE indicator_id = %s
          AND geo_id = %s
          AND fecha_utc >= %s
          AND fecha_utc < %s
          AND valor IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """

    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(
                    consulta,
                    (
                        indicador_id,
                        geo_id,
                        fecha_inicio,
                        fecha_fin,
                    ),
                )

                filas = cursor.fetchall()

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar PostgreSQL.",
        ) from exc

    mediciones = [
        {
            "fecha_utc": _fecha_utc(fecha),
            "valor": float(valor),
            "observaciones": int(cantidad),
        }
        for fecha, valor, cantidad in filas
    ]

    return {
        "indicador_id": indicador_id,
        "geo_id": geo_id,
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "agregacion": "media_horaria",
        "total_mediciones": len(mediciones),
        "unidad": UNIDADES_INDICADORES.get(
            indicador_id,
            "Unidad pendiente de verificar"
        ),
        "nota": (
            "Cada punto representa la media de las "
            "observaciones disponibles en una hora UTC. "
            "No representa necesariamente una hora completa."
        ),
        "mediciones": mediciones,
    }


# ============================================================
# EVALUACIÓN HISTÓRICA DE RIDGE - DEMO TFM
# ============================================================

@router.get("/predicciones/evaluacion")
def evaluacion_historica(
    fecha: str = Query("2026-05-29")
):
    """
    Devuelve la comparación entre precio SPOT real
    y predicción Ridge para una jornada histórica.

    Solo se permiten las dos fechas preparadas
    para la demostración del TFM.

    Los resultados son evaluaciones históricas
    simuladas, NO predicciones registradas en
    tiempo real el día anterior.
    """

    import csv
    import math

    fechas_permitidas = {
        "2026-05-29",
        "2026-04-05",
    }

    if fecha not in fechas_permitidas:
        raise HTTPException(
            status_code=400,
            detail=(
                "Fecha no disponible para la demo. "
                "Utiliza 2026-05-29 o 2026-04-05."
            ),
        )

    archivo = (
        Path(ROOT)
        / "ml-service"
        / "reports"
        / "demo"
        / f"comparacion_{fecha}.csv"
    )

    if not archivo.is_file():
        raise HTTPException(
            status_code=404,
            detail=(
                "No existe la evaluación de esta fecha. "
                "Ejecuta primero "
                "python -u scripts/evaluar_dias_demo.py"
            ),
        )

    try:
        with archivo.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as fichero:
            registros = list(
                csv.DictReader(fichero)
            )

        puntos = []

        for registro in registros:
            fecha_hora = datetime.fromisoformat(
                registro["fecha_hora_utc"].replace(
                    "Z", "+00:00"
                )
            )

            if fecha_hora.tzinfo is None:
                fecha_hora = fecha_hora.replace(
                    tzinfo=timezone.utc
                )

            fecha_hora = fecha_hora.astimezone(
                timezone.utc
            )

            real = float(
                registro["precio_real_eur_mwh"]
            )

            estimado = float(
                registro["precio_estimado_eur_mwh"]
            )

            if not (
                math.isfinite(real)
                and math.isfinite(estimado)
            ):
                raise ValueError(
                    "Se encontraron precios no válidos."
                )

            hora_local = fecha_hora.astimezone(
                ZoneInfo("Europe/Madrid")
            )

            puntos.append({
                "fecha_hora_utc": fecha_hora.isoformat(),
                "hora_espana": hora_local.strftime(
                    "%d/%m/%Y %H:%M %Z"
                ),
                "precio_real_eur_mwh": real,
                "precio_estimado_eur_mwh": estimado,
                "error_eur_mwh": estimado - real,
            })

        puntos.sort(
            key=lambda punto: punto["fecha_hora_utc"]
        )

        inicio_esperado = datetime.fromisoformat(
            f"{fecha}T00:00:00+00:00"
        )

        horas_esperadas = [
            (
                inicio_esperado + timedelta(hours=i)
            ).isoformat()
            for i in range(24)
        ]

        if [
            punto["fecha_hora_utc"]
            for punto in puntos
        ] != horas_esperadas:
            raise ValueError(
                "La evaluación no contiene las "
                "24 horas UTC esperadas."
            )

        errores = [
            punto["error_eur_mwh"]
            for punto in puntos
        ]

        mae = sum(
            abs(error) for error in errores
        ) / len(errores)

        rmse = math.sqrt(
            sum(
                error ** 2 for error in errores
            ) / len(errores)
        )

        reales = [
            punto["precio_real_eur_mwh"]
            for punto in puntos
        ]

        estimados = [
            punto["precio_estimado_eur_mwh"]
            for punto in puntos
        ]

    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "No se pudo leer correctamente "
                "la evaluación histórica."
            ),
        ) from exc

    return {
        "fecha_utc": fecha,
        "modelo": "Ridge",
        "unidad": "EUR/MWh",
        "horario_visualizacion": "Europe/Madrid",
        "total_horas": len(puntos),

        "metricas": {
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "precio_medio_real": round(
                sum(reales) / len(reales), 2
            ),
            "precio_medio_estimado": round(
                sum(estimados) / len(estimados), 2
            ),
            "horas_negativas_reales": sum(
                valor < 0 for valor in reales
            ),
            "horas_negativas_estimadas": sum(
                valor < 0 for valor in estimados
            ),
        },

        "comparacion": puntos,

        "advertencia": (
            "Evaluación histórica simulada. "
            "No representa una predicción "
            "registrada en tiempo real. "
            "Antes de presentarla como prueba "
            "independiente debe comprobarse que "
            "la fecha no formó parte del "
            "entrenamiento del modelo."
        ),
    }


# ============================================================
# SEGUIMIENTO DIARIO: PREDICCION GUARDADA VS. PRECIO REAL
# ============================================================

@router.get("/predicciones/seguimiento")
def seguimiento_diario(
    fecha: str | None = Query(
        None,
        description="Fecha objetivo UTC: YYYY-MM-DD",
    ),
):
    """
    Compara una prediccion Ridge registrada previamente
    con los precios SPOT reales de PostgreSQL.

    No vuelve a ejecutar el modelo.
    Solo consulta registros de los ultimos 7 dias.
    """

    import math
    import re

    carpeta = (
        Path(ROOT)
        / "ml-service"
        / "predictions"
        / "diario"
    )

    ahora = datetime.now(timezone.utc)
    limite = ahora - timedelta(days=7)

    if fecha is not None and not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", fecha
    ):
        raise HTTPException(
            422, "La fecha debe tener formato YYYY-MM-DD."
        )

    registros = []

    if carpeta.is_dir():
        for archivo in carpeta.glob("prediccion_*.json"):
            if not archivo.is_file():
                continue

            try:
                with archivo.open(encoding="utf-8") as f:
                    contenido = json.load(f)

                objetivo = contenido["fecha_objetivo_utc"]

                fecha_registro = contenido.get(
                    "fecha_registro_utc"
                )

                if fecha_registro:
                    generado = datetime.fromisoformat(
                        fecha_registro.replace(
                            "Z", "+00:00"
                        )
                    )

                    if generado.tzinfo is None:
                        continue

                    generado = generado.astimezone(
                        timezone.utc
                    )

                    origen_fecha = "registro_json"

                else:
                    generado = datetime.fromtimestamp(
                        archivo.stat().st_mtime,
                        tz=timezone.utc,
                    )

                    origen_fecha = "fecha_archivo"


                # No mostrar registros caducados.
                if not limite <= generado <= ahora:
                    continue

                # Validar que el nombre corresponde
                # al objetivo indicado en el JSON.
                if archivo.name != (
                    f"prediccion_{objetivo}.json"
                ):
                    continue

                registros.append({
                    "fecha_objetivo_utc": objetivo,
                    "fecha_registro_utc": generado.isoformat(),
                    "origen_fecha": origen_fecha,
                    "archivo": archivo,
                    "contenido": contenido,
                })

            except (
                OSError, ValueError, TypeError, KeyError
            ):
                continue

    registros.sort(
        key=lambda r: r["fecha_objetivo_utc"],
        reverse=True,
    )

    disponibles = [
        {
            "fecha_objetivo_utc": r["fecha_objetivo_utc"],
            "fecha_registro_utc": r["fecha_registro_utc"],
        }
        for r in registros
    ]

    if not registros:
        return {
            "estado": "sin_registros",
            "registros_disponibles": [],
            "total_horas": 0,
            "horas_comparadas": 0,
            "comparacion": [],
            "metricas": None,
            "mensaje": (
                "No hay predicciones diarias registradas "
                "durante los ultimos 7 dias."
            ),
        }

        # Por defecto, seguimiento de HOY en España.
    # La fecha objetivo identifica un bloque de 24 h UTC.
    hoy_espana = datetime.now(
        ZoneInfo("Europe/Madrid")
    ).date().isoformat()

    fecha_elegida = fecha or hoy_espana

    elegido = next(
        (
            registro
            for registro in registros
            if registro["fecha_objetivo_utc"] == fecha_elegida
        ),
        None,
    )

    if elegido is None:
        if fecha is not None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "No existe una predicción registrada "
                    "para la fecha seleccionada."
                ),
            )

        return {
            "estado": "sin_registro_hoy",
            "fecha_objetivo_utc": hoy_espana,
            "fecha_registro_utc": None,
            "total_horas": 0,
            "horas_comparadas": 0,
            "registros_disponibles": disponibles,
            "comparacion": [],
            "metricas": None,
            "mensaje": (
                "Hoy no existe una predicción registrada "
                "previamente para esta jornada. "
                "El seguimiento comenzará cuando se disponga "
                "de una predicción generada el día anterior."
            ),
            "advertencia": (
                "No se genera retroactivamente una predicción, "
                "para evitar presentar estimaciones posteriores "
                "como si se hubieran emitido ayer."
            ),
        }

    contenido = elegido["contenido"]
    objetivo = elegido["fecha_objetivo_utc"]

    try:
        inicio = datetime.fromisoformat(
            f"{objetivo}T00:00:00+00:00"
        )
        fin = inicio + timedelta(days=1)

        originales = contenido["predicciones"]

        if len(originales) != 24:
            raise ValueError(
                "El registro no contiene 24 predicciones."
            )

        predichos = {}

        for item in originales:
            instante = datetime.fromisoformat(
                item["fecha_hora_utc"].replace(
                    "Z", "+00:00"
                )
            ).astimezone(timezone.utc)

            precio = item.get(
                "precio_estimado_eur_mwh",
                item.get("precio_estimado"),
            )

            if precio is None:
                raise ValueError(
                    "Falta el precio estimado."
                )

            valor = float(precio)

            if not math.isfinite(valor):
                raise ValueError("Prediccion no valida.")

            if instante in predichos:
                raise ValueError("Hora duplicada.")

            predichos[instante] = valor

        horas_esperadas = {
            inicio + timedelta(hours=h)
            for h in range(24)
        }

        if set(predichos) != horas_esperadas:
            raise ValueError(
                "Las horas predichas no coinciden "
                "con el dia objetivo."
            )

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            422,
            "El registro de predicciones no es valido.",
        ) from exc

    consulta = """
        SELECT
            date_trunc('hour', fecha_utc) AS hora_utc,
            AVG(valor::double precision) AS precio_real,
            ARRAY_AGG(
                EXTRACT(MINUTE FROM fecha_utc)::int
                ORDER BY fecha_utc
            ) AS minutos
        FROM public.mediciones
        WHERE indicator_id = 600
          AND geo_id = 3
          AND fecha_utc >= %s
          AND fecha_utc < %s
          AND fecha_utc < date_trunc('hour', now())
          AND valor IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """

    try:
        with closing(conectar_postgres()) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(consulta, (inicio, fin))
                filas = cursor.fetchall()
    except Exception as exc:
        raise HTTPException(
            503, "No se pudieron consultar los precios reales."
        ) from exc

    # Solo consideramos horas con una medicion en
    # minuto 00, o cuatro en 00, 15, 30 y 45.
    reales = {}

    for instante, precio, minutos in filas:
        if precio is None:
            continue

        if tuple(minutos) not in {
            (0,),
            (0, 15, 30, 45),
        }:
            continue

        if instante.tzinfo is None:
            instante = instante.replace(
                tzinfo=timezone.utc
            )

        reales[
            instante.astimezone(timezone.utc)
        ] = float(precio)

    comparacion = []
    errores = []

    for instante in sorted(predichos):
        estimado = predichos[instante]
        real = reales.get(instante)

        hora_espana = instante.astimezone(
            ZoneInfo("Europe/Madrid")
        )

        punto = {
            "fecha_hora_utc": instante.isoformat(),
            "hora_espana": hora_espana.strftime(
                "%d/%m/%Y %H:%M %Z"
            ),
            "precio_estimado_eur_mwh": round(
                estimado, 4
            ),
            "precio_real_eur_mwh": (
                round(real, 4)
                if real is not None
                else None
            ),
        }

        if real is not None:
            errores.append(estimado - real)

        comparacion.append(punto)

    cantidad = len(errores)

    if cantidad:
        mae = sum(
            abs(error) for error in errores
        ) / cantidad

        rmse = math.sqrt(
            sum(error ** 2 for error in errores)
            / cantidad
        )

        metricas = {
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
        }
    else:
        metricas = None

    if cantidad == 24:
        estado = "completa"
        mensaje = "Evaluacion completa: 24 horas."
    elif cantidad > 0:
        estado = "parcial"
        mensaje = (
            f"Evaluacion parcial: {cantidad} de 24 horas."
        )
    else:
        estado = "pendiente"
        mensaje = (
            "Todavia no hay precios reales horarios "
            "completos disponibles para esta prediccion."
        )

    return {
        "estado": estado,
        "fecha_objetivo_utc": objetivo,
        "fecha_registro_utc": elegido[
            "fecha_registro_utc"
        ],
        "modelo": "Ridge",
        "origen_fecha_registro": elegido["origen_fecha"],
        "unidad": "EUR/MWh",
        "horario_visualizacion": "Europe/Madrid",
        "total_horas": 24,
        "horas_comparadas": cantidad,
        "registros_disponibles": disponibles,
        "metricas": metricas,
        "comparacion": comparacion,
        "mensaje": mensaje,
        "advertencia": (
            "El seguimiento usa la prediccion previamente "
            "guardada. Los valores reales se incorporan "
            "cuando estan disponibles en PostgreSQL. "
            "La disponibilidad de publicacion de los "
            "datos todavia debe validarse."
        ),
    }
