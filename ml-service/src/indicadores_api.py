
"""
GridMind AI - API de indicadores electricos.

Permite consultar:
- Catalogo de los 12 indicadores seleccionados.
- Mediciones historicas desde PostgreSQL.

Las series conservan su resolucion original.
No se mezclan ubicaciones ni magnitudes.
"""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

from predecir import conectar_postgres


router = APIRouter(
    prefix="/indicadores",
    tags=["Indicadores electricos"],
)


INDICADORES = {
    600: ("Precio mercado SPOT", "Precio", "€/MWh"),
    544: ("Demanda prevista peninsular", "Potencia", "Unidad original"),
    1293: ("Demanda real peninsular", "Potencia", "Unidad original"),
    542: ("Generacion solar prevista", "Potencia", "Unidad original"),
    12: ("Eolica terrestre programada", "Energia", "Unidad original"),
    14: ("Solar fotovoltaica programada", "Energia", "Unidad original"),
    1: ("Hidraulica UGH programada", "Energia", "Unidad original"),
    4: ("Nuclear programada", "Energia", "Unidad original"),
    9: ("Ciclo combinado programado", "Energia", "Unidad original"),
    25: ("Consumo bombeo programado", "Energia", "Unidad original"),
    10037: ("Generacion eolica medida", "Energia", "Unidad original"),
    10043: ("Generacion total medida", "Energia", "Unidad original"),
}


@router.get("")
def catalogo_indicadores():
    """Devuelve el catalogo de indicadores del proyecto."""

    return {
        "total": len(INDICADORES),
        "indicadores": [
            {
                "id": identificador,
                "nombre": nombre,
                "magnitud": magnitud,
                "unidad": unidad,
            }
            for identificador, (
                nombre, magnitud, unidad
            ) in INDICADORES.items()
        ],
    }


@router.get("/{indicador_id}/historico")
def historico_indicador(
    indicador_id: int,
    desde: date = Query(..., description="YYYY-MM-DD"),
    hasta: date = Query(..., description="YYYY-MM-DD"),
    geo_id: int | None = Query(
        None,
        description="Filtrar una zona geografica concreta",
    ),
):
    """
    Devuelve mediciones del indicador en el periodo solicitado.

    Maximo 7 dias naturales por consulta.
    Se conserva cada medicion con su zona geografica.
    """

    if indicador_id not in INDICADORES:
        raise HTTPException(
            status_code=404,
            detail="Indicador no incluido en GridMind AI.",
        )

    if hasta < desde:
        raise HTTPException(
            status_code=422,
            detail="La fecha hasta debe ser posterior o igual a desde.",
        )

    dias = (hasta - desde).days + 1

    if dias > 7:
        raise HTTPException(
            status_code=422,
            detail="Consulta un maximo de 7 dias.",
        )

    inicio = datetime.combine(
        desde,
        time.min,
        tzinfo=timezone.utc,
    )

    fin = datetime.combine(
        hasta + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    )

    consulta = """
        SELECT fecha_utc, valor, geo_id
        FROM public.mediciones
        WHERE indicator_id = %s
          AND fecha_utc >= %s
          AND fecha_utc < %s
    """

    parametros = [indicador_id, inicio, fin]

    if geo_id is not None:
        consulta += " AND geo_id = %s"
        parametros.append(geo_id)

    consulta += """
        ORDER BY fecha_utc, geo_id
        LIMIT 2001
    """

    try:
        conexion = conectar_postgres()

        try:
            with conexion.cursor() as cursor:
                cursor.execute(consulta, parametros)
                filas = cursor.fetchall()
        finally:
            conexion.close()

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar PostgreSQL.",
        ) from exc

    if len(filas) > 2000:
        raise HTTPException(
            status_code=422,
            detail=(
                "Demasiadas mediciones para una consulta. "
                "Reduce las fechas o selecciona geo_id."
            ),
        )

    nombre, magnitud, unidad = INDICADORES[indicador_id]

    mediciones = [
        {
            "fecha_utc": (
                fecha.replace(tzinfo=timezone.utc)
                if fecha.tzinfo is None
                else fecha.astimezone(timezone.utc)
            ).isoformat(),
            "valor": float(valor),
            "geo_id": geo,
        }
        for fecha, valor, geo in filas
        if valor is not None
    ]

    return {
        "indicador_id": indicador_id,
        "nombre": nombre,
        "magnitud": magnitud,
        "unidad": unidad,
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "geo_id_solicitado": geo_id,
        "total_mediciones": len(mediciones),
        "mediciones": mediciones,
        "nota": (
            "Datos originales sin agregacion. "
            "Verificar unidades y zonas antes "
            "de realizar comparaciones."
        ),
    }


@router.get("/{indicador_id}/zonas")
def zonas_disponibles(indicador_id: int):
    """
    Devuelve las zonas existentes en PostgreSQL
    para este indicador y la ultima medicion
    disponible en cada una.
    """

    if indicador_id not in INDICADORES:
        raise HTTPException(
            status_code=404,
            detail="Indicador no incluido en GridMind AI.",
        )

    consulta = """
        SELECT
            geo_id,
            MAX(fecha_utc) AS ultima_fecha
        FROM public.mediciones
        WHERE indicator_id = %s
        GROUP BY geo_id
        ORDER BY geo_id NULLS LAST
    """

    try:
        conexion = conectar_postgres()

        try:
            with conexion.cursor() as cursor:
                cursor.execute(
                    consulta,
                    (indicador_id,),
                )
                filas = cursor.fetchall()
        finally:
            conexion.close()

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="No se pudo consultar PostgreSQL.",
        ) from exc

    zonas = []

    for geo_id, ultima_fecha in filas:
        if geo_id is None:
            continue

        if ultima_fecha.tzinfo is None:
            ultima_fecha = ultima_fecha.replace(
                tzinfo=timezone.utc
            )
        else:
            ultima_fecha = ultima_fecha.astimezone(
                timezone.utc
            )

        zonas.append({
            "geo_id": geo_id,
            "ultima_fecha_utc": ultima_fecha.isoformat(),
            "ultimo_dia_utc": ultima_fecha.date().isoformat(),
        })

    return {
        "indicador_id": indicador_id,
        "total_zonas": len(zonas),
        "zonas": zonas,
        "nota": (
            "La fecha indica la ultima medicion almacenada, "
            "no garantiza que el dia este completo."
        ),
    }
