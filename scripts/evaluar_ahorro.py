"""GridMind AI - Evaluacion prospectiva del ahorro potencial.

Compara una hora de consumo flexible al dia elegida por Ridge con una
hora fija (03:00 UTC) y con el minimo real (referencia no alcanzable).
Usa SOLO archivos diarios JSON conservados antes del dia objetivo.
No genera predicciones, no modifica PostgreSQL y no reentrena modelos.

Desde la raiz del TFM:
    python scripts/evaluar_ahorro.py
    python scripts/evaluar_ahorro.py --kwh 3 --hora-fija-utc 3

Requiere: psycopg2-binary, python-dotenv.
"""

import argparse
import csv
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "ml-service" / "predictions"
ARCHIVO = BASE / "historico_evaluacion" / "diario"
OPERATIVO = BASE / "diario"
SALIDA = ROOT / "ml-service" / "reports" / "evaluacion_ahorro"

load_dotenv(ROOT / ".env")


def fecha_utc(texto):
    momento = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    if momento.tzinfo is None:
        raise ValueError("El timestamp no tiene zona horaria")
    return momento.astimezone(timezone.utc)


def cargar_prediccion(ruta):
    """Devuelve (dia, serie_horaria), o una causa de exclusion."""
    try:
        dato = json.loads(ruta.read_text(encoding="utf-8"))
        dia = datetime.strptime(dato["fecha_objetivo_utc"], "%Y-%m-%d").date()
        emision = fecha_utc(dato["fecha_registro_utc"])
        inicio = datetime.combine(dia, datetime.min.time(), timezone.utc)
        # La fecha real de registro debe anteceder el dia pronosticado.
        if emision >= inicio:
            raise ValueError("prediccion registrada durante/despues del dia objetivo")
        if emision < inicio - timedelta(days=14):
            raise ValueError("registro anormalmente antiguo (>14 dias)")
        items = dato["predicciones"]
        if len(items) != 24:
            raise ValueError("no contiene exactamente 24 predicciones")
        precios = {}
        for item in items:
            momento = fecha_utc(item["fecha_hora_utc"])
            if momento.date() != dia or momento.minute or momento.second or momento.microsecond:
                raise ValueError("timestamps fuera del dia o de horas exactas")
            hora = momento.hour
            if hora in precios:
                raise ValueError("horas duplicadas")
            valor = item.get("precio_estimado_eur_mwh", item.get("precio_estimado"))
            valor = float(valor)
            if not math.isfinite(valor):
                raise ValueError("prediccion no finita")
            precios[hora] = valor
        if set(precios) != set(range(24)):
            raise ValueError("faltan horas")
        return dia, precios, emision, None
    except (ValueError, KeyError, TypeError, json.JSONDecodeError, OSError) as exc:
        return None, None, None, f"{type(exc).__name__}: {exc}"


def cargar_reales(conexion, dia):
    """Lee 24 horas completas del indicador 600, zona Espana 3."""
    inicio = datetime.combine(dia, datetime.min.time(), timezone.utc)
    fin = inicio + timedelta(days=1)
    with conexion.cursor() as cursor:
        cursor.execute(
            """SELECT fecha_utc, valor FROM public.mediciones
               WHERE indicator_id = 600 AND geo_id = 3
                 AND fecha_utc >= %s AND fecha_utc < %s
               ORDER BY fecha_utc""",
            (inicio, fin),
        )
        filas = cursor.fetchall()
    minutos = {}
    for momento, valor in filas:
        if momento.tzinfo is None:
            raise ValueError("La base devuelve timestamps sin zona horaria")
        momento = momento.astimezone(timezone.utc)
        if momento.second or momento.microsecond:
            raise ValueError("Mediciones con segundos inesperados")
        minuto = momento.minute
        if minuto not in (0, 15, 30, 45):
            raise ValueError("Minuto no valido en el SPOT")
        valor = float(valor)
        if not math.isfinite(valor):
            raise ValueError("Medicion real nula o infinita")
        minutos.setdefault(momento.hour, {})
        if minuto in minutos[momento.hour]:
            raise ValueError("Medicion duplicada")
        minutos[momento.hour][minuto] = valor
    if set(minutos) != set(range(24)):
        raise ValueError("Dia real incompleto: faltan horas")
    reales = {}
    for hora, valores in minutos.items():
        if set(valores) not in ({0}, {0, 15, 30, 45}):
            raise ValueError(f"Hora {hora}: estructura de mediciones incompleta")
        reales[hora] = sum(valores.values()) / len(valores)
    return reales


def evaluar(dia, previsto, real, hora_fija, kwh):
    hora_ridge = min(previsto, key=lambda h: (previsto[h], h))
    hora_optima = min(real, key=lambda h: (real[h], h))
    escala = kwh / 1000  # €/MWh -> €/kWh
    coste_ridge = real[hora_ridge] * escala
    coste_fijo = real[hora_fija] * escala
    coste_optimo = real[hora_optima] * escala
    return {
        "fecha_utc": dia.isoformat(),
        "hora_ridge_utc": hora_ridge,
        "hora_fija_utc": hora_fija,
        "hora_optima_utc": hora_optima,
        "acierto_hora_minima": int(hora_ridge == hora_optima),
        "acierto_top3": int(hora_ridge in sorted(real, key=lambda h: (real[h], h))[:3]),
        "dia_con_precio_negativo": int(any(v < 0 for v in real.values())),
        "precio_real_ridge_eur_mwh": round(real[hora_ridge], 6),
        "precio_real_fijo_eur_mwh": round(real[hora_fija], 6),
        "coste_ridge_eur": round(coste_ridge, 8),
        "coste_fijo_eur": round(coste_fijo, 8),
        "coste_optimo_eur": round(coste_optimo, 8),
        "ahorro_frente_fijo_eur": round(coste_fijo - coste_ridge, 8),
        "brecha_frente_optimo_eur": round(coste_ridge - coste_optimo, 8),
    }


def resumen(filas):
    if not filas:
        return {"dias": 0}
    ahorro = sum(f["ahorro_frente_fijo_eur"] for f in filas)
    coste_fijo = sum(f["coste_fijo_eur"] for f in filas)
    return {
        "dias": len(filas),
        "acierto_hora_minima_pct": round(100 * sum(f["acierto_hora_minima"] for f in filas) / len(filas), 2),
        "acierto_top3_pct": round(100 * sum(f["acierto_top3"] for f in filas) / len(filas), 2),
        "ahorro_total_eur": round(ahorro, 6),
        "ahorro_medio_diario_eur": round(ahorro / len(filas), 6),
        "ahorro_pct_sobre_horario_fijo": round(100 * ahorro / coste_fijo, 2) if coste_fijo > 0 else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kwh", type=float, default=3, help="Consumo flexible durante una hora (3 kWh por defecto)")
    parser.add_argument("--hora-fija-utc", type=int, default=3, help="Hora fija UTC, de 0 a 23 (3 por defecto)")
    args = parser.parse_args()
    if not math.isfinite(args.kwh) or args.kwh <= 0 or not 0 <= args.hora_fija_utc <= 23:
        parser.error("--kwh debe ser positivo y --hora-fija-utc debe estar entre 0 y 23")

    candidatos = {}
    for carpeta in (ARCHIVO, OPERATIVO):
        for ruta in sorted(carpeta.glob("prediccion_????-??-??.json")):
            candidatos.setdefault(ruta.name, ruta)  # priorizar archivadas

    if not candidatos:
        print("No hay JSON diarios archivados ni operativos. Nada que evaluar.")
        return

    try:
        import psycopg2
        conexion = psycopg2.connect(
            host=os.getenv("PGHOST", "localhost"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "gridmind_ai"),
            user=os.getenv("PGUSER", "postgres"),
            password=os.getenv("PGPASSWORD", ""),
            connect_timeout=10,
        )
    except Exception as exc:
        raise SystemExit(f"No se puede conectar a PostgreSQL: {exc}") from exc

    resultados, excluidos = [], []
    hoy = datetime.now(timezone.utc).date()
    try:
        with conexion.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC'")
        for ruta in candidatos.values():
            dia, previsto, emision, error = cargar_prediccion(ruta)
            if error:
                excluidos.append({"archivo": ruta.name, "motivo": error})
                continue
            if dia >= hoy:
                excluidos.append({"archivo": ruta.name, "motivo": "dia objetivo aun no terminado"})
                continue
            try:
                real = cargar_reales(conexion, dia)
                fila = evaluar(dia, previsto, real, args.hora_fija_utc, args.kwh)
                fila["registro_prediccion_utc"] = emision.isoformat()
                resultados.append(fila)
            except (ValueError, TypeError) as exc:
                excluidos.append({"archivo": ruta.name, "motivo": str(exc)})
    finally:
        conexion.close()

    resultados.sort(key=lambda f: f["fecha_utc"])
    SALIDA.mkdir(parents=True, exist_ok=True)
    salida_csv = SALIDA / "comparacion_diaria.csv"
    if resultados:
        with salida_csv.open("w", encoding="utf-8-sig", newline="") as fichero:
            escritor = csv.DictWriter(fichero, fieldnames=list(resultados[0]))
            escritor.writeheader()
            escritor.writerows(resultados)

    no_negativos = [r for r in resultados if not r["dia_con_precio_negativo"]]
    negativos = [r for r in resultados if r["dia_con_precio_negativo"]]
    informe = {
        "metodo": "Predicciones diarias JSON registradas antes del dia objetivo; no backtesting reconstructivo",
        "advertencia": "La fecha de registro no certifica por si sola la publicacion de las entradas ni que el modelo no se entrenara con datos futuros. Auditar version del modelo antes de interpretar el resultado como evaluacion prospectiva estricta.",
        "limitacion": "Coste solo de energia SPOT; no representa la factura electrica. Las horas se definen en UTC.",
        "kwh_por_dia": args.kwh,
        "hora_fija_utc": args.hora_fija_utc,
        "total": resumen(resultados),
        "dias_con_precios_negativos": resumen(negativos),
        "dias_sin_precios_negativos": resumen(no_negativos),
        "predicciones_excluidas": excluidos,
    }
    salida_json = SALIDA / "resumen_ahorro.json"
    salida_json.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== GRIDMIND AI - EVALUACION DE AHORRO ===")
    print(f"Dias evaluados: {len(resultados)} | Excluidos: {len(excluidos)}")
    for titulo, datos in (("TOTAL", resultados), ("NEGATIVOS", negativos), ("SIN NEGATIVOS", no_negativos)):
        r = resumen(datos)
        print(f"{titulo}: {r}")
    print(f"Informe: {salida_json}")
    if resultados:
        print(f"Detalle: {salida_csv}")
    if excluidos:
        print("Exclusiones:")
        for e in excluidos[:15]:
            print(f"  {e['archivo']}: {e['motivo']}")


if __name__ == "__main__":
    main()
