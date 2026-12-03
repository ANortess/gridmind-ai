"""Fuentes de solo lectura para GridMind Assistant.

Consulta el catálogo completo de 12 indicadores, históricos y ámbitos disponibles,
además de comparaciones territoriales ya soportadas por GridMind.

Las predicciones Ridge se leen exclusivamente desde JSON existentes. Este módulo
no ejecuta modelos, pipelines, e·sios ni operaciones de escritura.
"""

import json
import math
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PREDICCIONES = ROOT / "ml-service" / "predictions"
METADATOS_GENERACION = ROOT / "data" / "processed" / "reports" / "metadatos_generacion.json"
MADRID = ZoneInfo("Europe/Madrid")
MAX_BYTES = 2_000_000
MAX_PUNTOS_CONSULTA = 2_000
MAX_PUNTOS_SERIE = 240

# Catálogo alineado con ml-service/src/indicadores_api.py y frontend/src/catalogo.js.
INDICADORES = {
    600: ("Precio mercado SPOT", "Precio", "EUR/MWh"),
    544: ("Demanda prevista peninsular", "Potencia", "Unidad original (no normalizada)"),
    1293: ("Demanda real peninsular", "Potencia", "Unidad original (no normalizada)"),
    542: ("Generación solar prevista", "Potencia", "Unidad original (no normalizada)"),
    12: ("Eólica terrestre programada", "Energía", "Unidad original (no normalizada)"),
    14: ("Solar fotovoltaica programada", "Energía", "Unidad original (no normalizada)"),
    1: ("Hidráulica UGH programada", "Energía", "Unidad original (no normalizada)"),
    4: ("Nuclear programada", "Energía", "Unidad original (no normalizada)"),
    9: ("Ciclo combinado programado", "Energía", "Unidad original (no normalizada)"),
    25: ("Consumo bombeo programado", "Energía", "Unidad original (no normalizada)"),
    10037: ("Generación eólica medida", "Energía", "Unidad original (no normalizada)"),
    10043: ("Generación total medida", "Energía", "Unidad original (no normalizada)"),
}
INDICADORES_GENERACION = {
    10037: "Generación eólica medida",
    10043: "Generación total medida",
}
PAISES_SPOT = {
    1: "Portugal",
    2: "Francia",
    3: "España",
    8826: "Alemania",
    8827: "Bélgica",
    8828: "Países Bajos",
}


class DatosNoDisponibles(Exception):
    """No existe la fuente solicitada o no hay observaciones."""


class DatosInvalidos(Exception):
    """Existe una fuente, pero no cumple el contrato del proyecto."""


@contextmanager
def _conexion_solo_lectura():
    """Abre PostgreSQL en modo read-only para las consultas del agente."""
    from predecir import conectar_postgres

    conexion = conectar_postgres()
    try:
        # conectar_postgres() ejecuta SET TIME ZONE 'UTC', que abre una
        # transacción. Se cierra ese ajuste de sesión antes de set_session().
        conexion.commit()
        conexion.set_session(readonly=True)
        yield conexion
    finally:
        conexion.close()


def _fecha_estricta(valor, nombre):
    if isinstance(valor, datetime):
        raise ValueError(f"{nombre} debe ser una fecha YYYY-MM-DD, no una fecha-hora.")
    try:
        resultado = date.fromisoformat(str(valor))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{nombre} debe tener formato YYYY-MM-DD.") from exc
    if resultado.isoformat() != str(valor):
        raise ValueError(f"{nombre} debe tener formato YYYY-MM-DD.")
    return resultado


def _validar_periodo(desde, hasta, max_dias=7):
    inicio = _fecha_estricta(desde, "desde")
    fin = _fecha_estricta(hasta, "hasta")
    if fin < inicio:
        raise ValueError("La fecha hasta debe ser posterior o igual a desde.")
    dias = (fin - inicio).days + 1
    if dias > max_dias:
        raise ValueError(f"La consulta admite un máximo de {max_dias} días naturales.")
    return inicio, fin


def _fecha_iso(valor):
    if valor is None:
        return None
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc).isoformat()


def _nombre_zona(indicador_id, geo_id, nombres_generacion=None):
    if geo_id is None:
        return "Ámbito no especificado"
    geo_id = int(geo_id)
    if indicador_id == 600 and geo_id in PAISES_SPOT:
        return PAISES_SPOT[geo_id]
    if geo_id == 8741:
        return "Península"
    if indicador_id in INDICADORES_GENERACION:
        nombre = (nombres_generacion or {}).get(geo_id)
        if nombre:
            return str(nombre)
    return f"Geo {geo_id} (nombre no verificado)"


def _nombres_generacion(indicador_id):
    """Carga exclusivamente nombres presentes en los metadatos del proyecto."""
    if indicador_id not in INDICADORES_GENERACION or not METADATOS_GENERACION.is_file():
        return {}
    try:
        with METADATOS_GENERACION.open("r", encoding="utf-8") as archivo:
            contenido = json.load(archivo)
        nombres = {}
        # Completa nombres comunes con ambos ficheros y prioriza el solicitado.
        for clave in ("10043", "10037", str(indicador_id)):
            for zona in contenido.get(clave, {}).get("zonas", []):
                if zona.get("geo_id") is not None and zona.get("geo_name"):
                    nombres[int(zona["geo_id"])] = str(zona["geo_name"])
        return nombres
    except (OSError, UnicodeError, ValueError, TypeError, KeyError):
        return {}


def listar_indicadores():
    """Devuelve el catálogo completo y las unidades conocidas del proyecto."""
    return {
        "estado": "disponible",
        "total": len(INDICADORES),
        "indicadores": [
            {
                "indicador_id": identificador,
                "nombre": nombre,
                "magnitud": magnitud,
                "unidad": unidad,
            }
            for identificador, (nombre, magnitud, unidad) in INDICADORES.items()
        ],
        "fuente": "GridMind AI: ml-service/src/indicadores_api.py y frontend/src/catalogo.js",
        "nota": (
            "La unidad EUR/MWh está identificada para SPOT. Para los demás "
            "indicadores se conserva la unidad original y no se normaliza "
            "hasta verificar sus metadatos."
        ),
    }


def listar_zonas_indicador(indicador_id):
    """Lista los geo_id que realmente existen para un indicador."""
    if isinstance(indicador_id, bool) or int(indicador_id) not in INDICADORES:
        raise ValueError("Indicador no incluido en el catálogo de GridMind AI.")
    indicador_id = int(indicador_id)
    consulta = """
        SELECT geo_id, MAX(fecha_utc), COUNT(*)
        FROM public.mediciones
        WHERE indicator_id = %s
        GROUP BY geo_id
        ORDER BY geo_id NULLS LAST
    """
    with _conexion_solo_lectura() as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(consulta, (indicador_id,))
            filas = cursor.fetchall()

    nombres = _nombres_generacion(indicador_id)
    zonas = []
    for geo_id, ultima, total in filas:
        if geo_id is None:
            continue
        zonas.append({
            "geo_id": int(geo_id),
            "nombre": _nombre_zona(indicador_id, geo_id, nombres),
            "nombre_verificado": (
                indicador_id == 600 and int(geo_id) in PAISES_SPOT
            ) or int(geo_id) == 8741 or (
                indicador_id in INDICADORES_GENERACION and int(geo_id) in nombres
            ),
            "ultima_medicion_utc": _fecha_iso(ultima),
            "numero_observaciones": int(total),
        })
    if not zonas:
        raise DatosNoDisponibles("No hay ámbitos geográficos almacenados para ese indicador.")
    return {
        "estado": "disponible",
        "indicador_id": indicador_id,
        "nombre_indicador": INDICADORES[indicador_id][0],
        "total_zonas": len(zonas),
        "zonas": zonas,
        "fuente": "PostgreSQL: public.mediciones + metadatos oficiales guardados cuando existen",
        "nota": (
            "Los geo_id proceden de PostgreSQL. Los nombres solo se consideran "
            "verificados cuando están respaldados por el catálogo de países SPOT, "
            "el ámbito peninsular conocido o los metadatos de generación."
        ),
    }


def consultar_indicador(indicador_id, desde, hasta, geo_id=None):
    """Consulta un indicador histórico por hora UTC sin mezclar geo_id.

    El resultado agrega mediante AVG las observaciones que caen dentro de cada
    hora, igual que las consultas de comparación territorial del proyecto.
    """
    if isinstance(indicador_id, bool) or int(indicador_id) not in INDICADORES:
        raise ValueError("Indicador no incluido en el catálogo de GridMind AI.")
    indicador_id = int(indicador_id)
    inicio, fin = _validar_periodo(desde, hasta, max_dias=7)
    if geo_id is not None and (isinstance(geo_id, bool) or not str(geo_id).lstrip("-").isdigit()):
        raise ValueError("geo_id debe ser un identificador entero.")
    geo_id = int(geo_id) if geo_id is not None else None

    desde_utc = datetime.combine(inicio, time.min, tzinfo=timezone.utc)
    hasta_utc = datetime.combine(fin + timedelta(days=1), time.min, tzinfo=timezone.utc)
    consulta = """
        SELECT
            geo_id,
            date_trunc('hour', fecha_utc) AS hora_utc,
            AVG(valor) AS valor_medio,
            MIN(valor) AS valor_minimo,
            MAX(valor) AS valor_maximo,
            COUNT(*) AS observaciones
        FROM public.mediciones
        WHERE indicator_id = %s
          AND fecha_utc >= %s
          AND fecha_utc < %s
          AND valor IS NOT NULL
    """
    parametros = [indicador_id, desde_utc, hasta_utc]
    if geo_id is not None:
        consulta += " AND geo_id = %s"
        parametros.append(geo_id)
    consulta += """
        GROUP BY geo_id, hora_utc
        ORDER BY hora_utc, geo_id
        LIMIT %s
    """
    parametros.append(MAX_PUNTOS_CONSULTA + 1)

    with _conexion_solo_lectura() as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(consulta, tuple(parametros))
            filas = cursor.fetchall()

    if len(filas) > MAX_PUNTOS_CONSULTA:
        raise DatosInvalidos(
            "La consulta devuelve demasiados puntos. Selecciona un geo_id o reduce el periodo."
        )
    if not filas:
        raise DatosNoDisponibles("No hay mediciones para ese indicador, ámbito y periodo.")

    nombres = _nombres_generacion(indicador_id)
    por_zona = defaultdict(list)
    serie = []
    for geo, hora, media, minimo, maximo, observaciones in filas:
        if media is None:
            continue
        valores = [float(media), float(minimo), float(maximo)]
        if not all(math.isfinite(x) for x in valores):
            raise DatosInvalidos("El histórico contiene valores no finitos.")
        geo_normalizado = int(geo) if geo is not None else None
        punto = {
            "fecha_hora_utc": _fecha_iso(hora),
            "geo_id": geo_normalizado,
            "zona": _nombre_zona(indicador_id, geo_normalizado, nombres),
            "valor_medio_horario": round(valores[0], 4),
            "valor_minimo_observado": round(valores[1], 4),
            "valor_maximo_observado": round(valores[2], 4),
            "observaciones": int(observaciones),
        }
        serie.append(punto)
        por_zona[geo_normalizado].append(punto)

    resumen = []
    for geo, puntos in por_zona.items():
        medias = [p["valor_medio_horario"] for p in puntos]
        resumen.append({
            "geo_id": geo,
            "zona": _nombre_zona(indicador_id, geo, nombres),
            "media_horaria_media": round(sum(medias) / len(medias), 4),
            "minimo_horario": round(min(p["valor_minimo_observado"] for p in puntos), 4),
            "maximo_horario": round(max(p["valor_maximo_observado"] for p in puntos), 4),
            "horas_con_datos": len(puntos),
            "observaciones_originales": sum(p["observaciones"] for p in puntos),
            "primera_hora_utc": puntos[0]["fecha_hora_utc"],
            "ultima_hora_utc": puntos[-1]["fecha_hora_utc"],
        })

    nombre, magnitud, unidad = INDICADORES[indicador_id]
    incluir_serie = len(serie) <= MAX_PUNTOS_SERIE
    return {
        "estado": "disponible",
        "tipo": "historico_indicador",
        "indicador_id": indicador_id,
        "nombre_indicador": nombre,
        "magnitud": magnitud,
        "unidad": unidad,
        "desde_utc": desde_utc.isoformat(),
        "hasta_exclusivo_utc": hasta_utc.isoformat(),
        "geo_id_solicitado": geo_id,
        "agregacion": "media_observaciones_por_hora",
        "resumen_por_zona": resumen,
        "total_puntos_horarios": len(serie),
        "serie": serie if incluir_serie else [],
        "serie_omitida_por_longitud": not incluir_serie,
        "fuente": "PostgreSQL: public.mediciones",
        "nota": (
            "Los valores son medias de observaciones dentro de cada hora UTC; "
            "no se suman ni se mezclan ámbitos geográficos. Para magnitudes "
            "distintas de SPOT, la unidad se mantiene como unidad original "
            "hasta verificar sus metadatos."
        ),
    }


def comparar_indicadores(indicador_ids, desde, hasta, geo_id=None):
    """Devuelve resúmenes separados; nunca resta magnitudes incompatibles."""
    if not isinstance(indicador_ids, (list, tuple)) or any(isinstance(x, bool) for x in indicador_ids):
        raise ValueError("Selecciona una lista de indicadores enteros.")
    try:
        ids = list(dict.fromkeys(int(x) for x in indicador_ids))
    except (TypeError, ValueError) as exc:
        raise ValueError("Los identificadores de indicador deben ser enteros.") from exc
    if not 2 <= len(ids) <= 5:
        raise ValueError("Selecciona entre 2 y 5 indicadores diferentes.")
    if any(x not in INDICADORES for x in ids):
        raise ValueError("Todos los indicadores deben pertenecer al catálogo GridMind AI.")
    resultados = []
    for identificador in ids:
        resultados.append(
            consultar_indicador(identificador, desde, hasta, geo_id=geo_id)
        )
    return {
        "estado": "disponible",
        "tipo": "comparacion_indicadores",
        "resultados_independientes": resultados,
        "fuente": "PostgreSQL: public.mediciones",
        "nota": (
            "Cada indicador se resume por separado. No se calcula una diferencia "
            "numérica directa entre magnitudes o unidades que pueden ser distintas."
        ),
    }


def _comparar_zonas(indicador_id, geo_ids, dias, tipo):
    if indicador_id not in INDICADORES:
        raise ValueError("Indicador no incluido en el catálogo de GridMind AI.")
    if not isinstance(geo_ids, (list, tuple)) or any(isinstance(x, bool) for x in geo_ids):
        raise ValueError("geo_ids debe ser una lista de identificadores enteros.")
    try:
        ids = list(dict.fromkeys(int(x) for x in geo_ids))
    except (TypeError, ValueError) as exc:
        raise ValueError("Los geo_id deben ser enteros.") from exc
    if len(ids) < 2 or len(ids) > 3:
        raise ValueError("Selecciona entre 2 y 3 geo_id diferentes.")
    if isinstance(dias, bool) or not isinstance(dias, int) or not 1 <= dias <= 30:
        raise ValueError("El periodo de comparación debe estar entre 1 y 30 días.")

    consulta_ultimas = """
        SELECT geo_id, MAX(fecha_utc)
        FROM public.mediciones
        WHERE indicator_id = %s AND geo_id = ANY(%s)
        GROUP BY geo_id
    """
    consulta_serie = """
        SELECT geo_id, date_trunc('hour', fecha_utc) AS hora_utc, AVG(valor)
        FROM public.mediciones
        WHERE indicator_id = %s
          AND geo_id = ANY(%s)
          AND fecha_utc >= %s
          AND fecha_utc <= %s
          AND valor IS NOT NULL
        GROUP BY geo_id, hora_utc
        ORDER BY hora_utc, geo_id
    """
    with _conexion_solo_lectura() as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(consulta_ultimas, (indicador_id, ids))
            ultimas = {int(g): f for g, f in cursor.fetchall()}
            if any(g not in ultimas for g in ids):
                raise DatosNoDisponibles("Alguno de los ámbitos seleccionados no tiene datos.")
            ultima_comun = min(ultimas.values())
            if ultima_comun.tzinfo is None:
                ultima_comun = ultima_comun.replace(tzinfo=timezone.utc)
            desde = datetime.combine(
                ultima_comun.date() - timedelta(days=dias - 1),
                time.min,
                tzinfo=timezone.utc,
            )
            cursor.execute(consulta_serie, (indicador_id, ids, desde, ultima_comun))
            filas = cursor.fetchall()

    por_hora = defaultdict(dict)
    for geo, hora, valor in filas:
        if valor is not None:
            numero = float(valor)
            if not math.isfinite(numero):
                raise DatosInvalidos("La comparación contiene valores no finitos.")
            por_hora[hora][int(geo)] = numero
    horas_comunes = sorted(
        hora for hora, valores in por_hora.items()
        if all(geo in valores for geo in ids)
    )
    if not horas_comunes:
        raise DatosNoDisponibles("No hay horas comunes suficientes para comparar esos ámbitos.")

    nombres = _nombres_generacion(indicador_id)
    serie = [
        {
            "fecha_hora_utc": _fecha_iso(hora),
            **{
                str(geo): round(por_hora[hora][geo], 4)
                for geo in ids
            },
        }
        for hora in horas_comunes
    ]
    resumen = []
    for geo in ids:
        valores = [por_hora[h][geo] for h in horas_comunes]
        resumen.append({
            "geo_id": geo,
            "zona": _nombre_zona(indicador_id, geo, nombres),
            "valor_medio": round(sum(valores) / len(valores), 4),
            "valor_minimo": round(min(valores), 4),
            "valor_maximo": round(max(valores), 4),
            "horas_comparadas": len(valores),
            "ultima_medicion_utc": _fecha_iso(ultimas[geo]),
        })

    unidad = "EUR/MWh" if indicador_id == 600 else "Unidad original (no normalizada)"
    return {
        "estado": "disponible",
        "tipo": tipo,
        "indicador_id": indicador_id,
        "nombre_indicador": INDICADORES[indicador_id][0],
        "unidad": unidad,
        "agregacion": "media_observaciones_por_hora",
        "dias_solicitados": dias,
        "total_horas_comunes": len(horas_comunes),
        "desde_utc": _fecha_iso(desde),
        "hasta_utc": _fecha_iso(horas_comunes[-1]),
        "resumen": resumen,
        "serie": serie if len(serie) <= MAX_PUNTOS_SERIE else [],
        "serie_omitida_por_longitud": len(serie) > MAX_PUNTOS_SERIE,
        "fuente": "PostgreSQL: public.mediciones",
        "nota": (
            "Comparación calculada sobre las mismas horas UTC. "
            "Los valores son medias horarias de observaciones; no son datos "
            "en tiempo real. La unidad física de generación está pendiente "
            "de validación."
        ) if indicador_id in INDICADORES_GENERACION else (
            "Comparación de precios SPOT calculada sobre las mismas horas UTC."
        ),
    }


def comparar_generacion_territorial(indicador_id, geo_ids, dias=7):
    """Compara 2-3 zonas para generación eólica o generación total medida."""
    if indicador_id not in INDICADORES_GENERACION:
        raise ValueError("La comparación territorial está disponible para los indicadores 10037 y 10043.")
    return _comparar_zonas(
        int(indicador_id), geo_ids, dias, "comparacion_generacion_territorial"
    )


def comparar_precios_spot(geo_ids, dias=7):
    """Compara precios SPOT entre países admitidos por el proyecto."""
    if not isinstance(geo_ids, (list, tuple)) or any(isinstance(x, bool) for x in geo_ids):
        raise ValueError("geo_ids debe ser una lista de países admitidos.")
    try:
        ids = list(dict.fromkeys(int(x) for x in geo_ids))
    except (TypeError, ValueError) as exc:
        raise ValueError("Los geo_id deben ser enteros.") from exc
    if not ids or any(x not in PAISES_SPOT for x in ids):
        raise ValueError(f"Geo ID SPOT admitidos: {sorted(PAISES_SPOT)}.")
    if len(ids) > 3:
        raise ValueError("Selecciona un máximo de 3 países.")
    return _comparar_zonas(600, ids, dias, "comparacion_precios_spot_paises")


def _fecha_manana(hoy=None):
    if hoy is None:
        hoy = datetime.now(MADRID).date()
    return hoy + timedelta(days=1)


def _leer_archivo(ruta):
    if not ruta.is_file():
        raise DatosNoDisponibles(f"No hay una predicción guardada para esa fecha ({ruta.name}).")
    if ruta.stat().st_size > MAX_BYTES:
        raise DatosInvalidos("El archivo de predicción supera el tamaño permitido.")
    try:
        with ruta.open(encoding="utf-8") as archivo:
            contenido = json.load(archivo)
    except (OSError, UnicodeError, ValueError) as exc:
        raise DatosInvalidos("No se pudo interpretar el JSON guardado.") from exc
    if not isinstance(contenido, dict):
        raise DatosInvalidos("La predicción JSON no es un objeto válido.")
    if contenido.get("unidad") != "EUR/MWh":
        raise DatosInvalidos("La unidad del archivo no coincide con EUR/MWh.")
    return contenido


def _normalizar_horas(contenido, inicio, cantidad, semanal=False):
    filas = contenido.get("predicciones")
    if not isinstance(filas, list) or len(filas) != cantidad:
        raise DatosInvalidos(f"Se esperaban exactamente {cantidad} predicciones horarias.")
    horas = []
    for i, fila in enumerate(filas):
        if not isinstance(fila, dict):
            raise DatosInvalidos("Una fila de predicción no es un objeto.")
        try:
            timestamp = datetime.fromisoformat(fila["fecha_hora_utc"].replace("Z", "+00:00"))
            precio_original = fila["precio_estimado_eur_mwh"] if semanal else fila["precio_estimado"]
            if isinstance(precio_original, bool):
                raise ValueError("El precio no puede ser booleano")
            precio = float(precio_original)
        except (KeyError, AttributeError, TypeError, ValueError) as exc:
            raise DatosInvalidos("Hay horas o precios con formato inválido.") from exc
        if timestamp.tzinfo is None or not math.isfinite(precio):
            raise DatosInvalidos("Se han detectado fechas sin zona UTC o precios no finitos.")
        hora_utc = timestamp.astimezone(timezone.utc)
        esperado = datetime.combine(inicio, time.min, tzinfo=timezone.utc) + timedelta(hours=i)
        if hora_utc != esperado:
            raise DatosInvalidos("Las horas no son consecutivas o no coinciden con la fecha objetivo UTC.")
        if semanal and fila.get("dia_horizonte") != (i // 24) + 1:
            raise DatosInvalidos("La etiqueta del horizonte semanal no coincide con su día.")
        horas.append({"fecha_hora_utc": hora_utc.isoformat(), "precio_estimado_eur_mwh": precio})
    return horas


def _resumen(horas):
    minimo = min(horas, key=lambda x: x["precio_estimado_eur_mwh"])
    maximo = max(horas, key=lambda x: x["precio_estimado_eur_mwh"])
    return {
        "precio_medio": round(sum(h["precio_estimado_eur_mwh"] for h in horas) / len(horas), 2),
        "precio_minimo": round(minimo["precio_estimado_eur_mwh"], 2),
        "hora_minima_utc": minimo["fecha_hora_utc"],
        "precio_maximo": round(maximo["precio_estimado_eur_mwh"], 2),
        "hora_maxima_utc": maximo["fecha_hora_utc"],
        "unidad": "EUR/MWh",
        "numero_horas": len(horas),
    }


def prediccion_manana(hoy=None, base=None):
    """Lee el archivo diario de mañana; nunca crea uno nuevo."""
    objetivo = _fecha_manana(hoy)
    ruta = (Path(base) if base is not None else PREDICCIONES) / "diario" / f"prediccion_{objetivo}.json"
    datos = _leer_archivo(ruta)
    if datos.get("fecha_objetivo_utc") != objetivo.isoformat():
        raise DatosInvalidos("La fecha objetivo del archivo diario no coincide.")
    horas = _normalizar_horas(datos, objetivo, 24)
    return {
        "estado": "disponible", "tipo": "prediccion_diaria", "fecha_objetivo_utc": objetivo.isoformat(),
        "modelo": datos.get("modelo", "Ridge"), "resumen": _resumen(horas), "horas": horas,
        "fuente": f"ml-service/predictions/diario/{ruta.name}",
        "fecha_registro_utc": datos.get("fecha_registro_utc"),
        "advertencia": datos.get("advertencia", "Predicción experimental; no equivale al precio real."),
    }


def prediccion_semanal(dia_horizonte=0, hoy=None, base=None):
    """Lee una semana ya guardada. dia_horizonte: 0=resumen; 1..7=detalle diario."""
    if isinstance(dia_horizonte, bool) or not isinstance(dia_horizonte, int) or not 0 <= dia_horizonte <= 7:
        raise ValueError("El horizonte debe ser un entero de 0 a 7.")
    objetivo = _fecha_manana(hoy)
    ruta = (Path(base) if base is not None else PREDICCIONES) / "semanal" / f"prediccion_semanal_{objetivo}.json"
    datos = _leer_archivo(ruta)
    if datos.get("primer_dia_utc") != objetivo.isoformat():
        raise DatosInvalidos("El primer día del archivo semanal no coincide con mañana.")
    ultimo = objetivo + timedelta(days=6)
    if datos.get("ultimo_dia_utc") != ultimo.isoformat():
        raise DatosInvalidos("El último día del archivo semanal es incorrecto.")
    horas = _normalizar_horas(datos, objetivo, 168, semanal=True)
    dias = []
    for i in range(7):
        tramo = horas[i * 24:(i + 1) * 24]
        dias.append({"dia_horizonte": i + 1, "fecha_objetivo_utc": (objetivo + timedelta(days=i)).isoformat(), **_resumen(tramo)})
    respuesta = {
        "estado": "disponible", "tipo": "prediccion_semanal", "primer_dia_utc": objetivo.isoformat(),
        "ultimo_dia_utc": ultimo.isoformat(), "modelo": datos.get("modelo", "Ridge multihorizonte"),
        "resumen_semana": _resumen(horas), "dias": dias,
        "fuente": f"ml-service/predictions/semanal/{ruta.name}",
        "advertencia": datos.get("advertencia", "Predicción experimental; precisión variable por horizonte."),
    }
    if dia_horizonte:
        respuesta["detalle_dia"] = {**dias[dia_horizonte - 1], "horas": horas[(dia_horizonte - 1) * 24:dia_horizonte * 24]}
    return respuesta


def spot_fecha(fecha):
    """Consulta SOLO SELECT sobre un día SPOT español real, agrupado por hora UTC."""
    objetivo = _fecha_estricta(fecha, "fecha")
    if objetivo > datetime.now(timezone.utc).date():
        raise DatosNoDisponibles("No se consultan precios reales de fechas futuras.")
    desde = datetime.combine(objetivo, time.min, timezone.utc)
    hasta = desde + timedelta(days=1)
    with _conexion_solo_lectura() as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(
                """SELECT date_trunc('hour', fecha_utc), AVG(valor), COUNT(*)
                   FROM public.mediciones
                   WHERE indicator_id = %s AND geo_id = %s
                     AND fecha_utc >= %s AND fecha_utc < %s AND valor IS NOT NULL
                   GROUP BY 1 ORDER BY 1""",
                (600, 3, desde, hasta),
            )
            filas = cursor.fetchall()
    horas = []
    for instante, valor, n in filas:
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        valor = float(valor)
        if not math.isfinite(valor):
            raise DatosInvalidos("El histórico contiene un precio no finito.")
        horas.append({
            "fecha_hora_utc": instante.astimezone(timezone.utc).isoformat(),
            "precio_real_eur_mwh": round(valor, 4),
            "observaciones": int(n),
        })
    if not horas:
        raise DatosNoDisponibles(f"No hay datos SPOT publicados para {fecha}.")
    puntos = [
        {"fecha_hora_utc": h["fecha_hora_utc"], "precio_estimado_eur_mwh": h["precio_real_eur_mwh"]}
        for h in horas
    ]
    return {
        "estado": "disponible", "tipo": "spot_historico_real", "fecha_objetivo_utc": objetivo.isoformat(),
        "resumen": _resumen(puntos), "horas": horas,
        "fuente": "PostgreSQL: public.mediciones (indicator_id=600, geo_id=3)",
        "advertencia": "Valores reales de e·sios agregados por hora UTC; un día puede estar incompleto.",
    }
