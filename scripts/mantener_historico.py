#!/usr/bin/env python3
"""Retención UTC por indicador: 120 meses cerrados, más el actual."""
import csv
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INFORME = ROOT / 'data' / 'processed' / 'reports' / 'informe_limpieza.csv'
CRITICOS = {600}  # Añadir aquí los indicadores imprescindibles del modelo Gold.


def desplazar_mes(fecha, meses):
    total = fecha.year * 12 + fecha.month - 1 + meses
    return datetime(total // 12, total % 12 + 1, 1, tzinfo=timezone.utc)


def ventana(ahora=None):
    actual = desplazar_mes(ahora or datetime.now(timezone.utc), 0)
    return desplazar_mes(actual, -120), actual


def evaluar_cobertura(ids, corte, actual, informe):
    esperados, problemas = {}, {ind: [] for ind in ids}
    with informe.open(encoding='utf-8-sig', newline='') as f:
        for fila in csv.DictReader(f):
            mes = datetime.strptime(fila['mes_utc'], '%Y-%m').replace(tzinfo=timezone.utc)
            ind = int(fila['indicator_id'])
            if ind not in ids or not corte <= mes < actual:
                continue
            etiqueta = mes.strftime('%Y-%m')
            clave = (ind, etiqueta)
            if clave in esperados:
                raise RuntimeError(f'Mes repetido en informe: {clave}')
            cantidad = int(fila['filas_silver'])
            if cantidad < 0:
                raise RuntimeError(f'Conteo inválido: {clave}')
            esperados[clave] = cantidad
            if fila['csv_origen_mes_existe'].lower() != 'true':
                problemas[ind].append(f'{etiqueta}: falta CSV de origen')
            if cantidad == 0:
                problemas[ind].append(f'{etiqueta}: sin datos Silver')
            if int(fila['instantes_con_conflicto']) > 0:
                problemas[ind].append(f'{etiqueta}: conflictos')
    for ind in ids:
        for n in range(120):
            etiqueta = desplazar_mes(corte, n).strftime('%Y-%m')
            if (ind, etiqueta) not in esperados:
                problemas[ind].append(f'{etiqueta}: falta en informe')
    return esperados, problemas


def mantener(conn, ids, corte, actual, aplicar=False):
    if not INFORME.is_file():
        raise RuntimeError(f'Falta el informe de limpieza: {INFORME}')
    esperados, problemas = evaluar_cobertura(ids, corte, actual, INFORME)
    print(f'\n=== RETENCIÓN: desde {corte:%Y-%m-%d} UTC ===')
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute('LOCK TABLE mediciones IN SHARE ROW EXCLUSIVE MODE')
            cur.execute('''SELECT indicator_id, to_char(fecha_utc AT TIME ZONE 'UTC', 'YYYY-MM'), COUNT(*)
                           FROM mediciones WHERE fecha_utc >= %s AND fecha_utc < %s
                           AND indicator_id = ANY(%s) GROUP BY 1, 2''', (corte, actual, list(ids)))
            reales = {(ind, mes): cantidad for ind, mes, cantidad in cur.fetchall()}
            for (ind, mes), cantidad in esperados.items():
                if reales.get((ind, mes), 0) != cantidad:
                    problemas[ind].append(f'{mes}: conteo PostgreSQL/Silver diferente')
            aptos = [ind for ind in ids if not problemas[ind]]
            if any(problemas[ind] for ind in ids if ind in CRITICOS):
                print('AVISO: indicador crítico incompleto; retención global aplazada.')
                aptos = []
            for ind, avisos in problemas.items():
                if avisos:
                    detalle = '; '.join(avisos)
                    print(f'AVISO: {ind}: retención aplazada. {detalle}')
                    if aplicar:
                        cur.execute('''INSERT INTO actualizaciones (indicador_id, periodo, accion, estado, registros, detalle)
                                       VALUES (%s, %s, 'retencion', 'aplazada', 0, %s)''',
                                    (ind, corte.strftime('%Y-%m'), detalle))
            cur.execute('''SELECT indicator_id, COUNT(*) FROM mediciones
                           WHERE fecha_utc < %s AND indicator_id = ANY(%s) GROUP BY 1''', (corte, list(ids)))
            antiguas = dict(cur.fetchall())
            retirables = sum(antiguas.get(ind, 0) for ind in aptos)
            print(f'Indicadores aptos: {len(aptos)}/{len(ids)}')
            print(f'Registros retirables: {retirables:,}')
            print(f'Registros antiguos protegidos: {sum(antiguas.values()) - retirables:,}')
            if aplicar and retirables:
                cur.execute('DELETE FROM mediciones WHERE fecha_utc < %s AND indicator_id = ANY(%s)', (corte, aptos))
                eliminadas = cur.rowcount
                cur.execute('''INSERT INTO actualizaciones (periodo, accion, estado, registros, detalle)
                               VALUES (%s, 'retencion', 'ok', %s, %s)''',
                            (corte.strftime('%Y-%m'), eliminadas, f'120 meses UTC; indicadores: {aptos}'))
                print(f'Registros retirados: {eliminadas:,}')
            elif not aplicar:
                print('SIMULACIÓN: no se elimina ningún registro.')
            else:
                print('No hay registros aptos para retirar.')
    return retirables


if __name__ == '__main__':
    from importar_postgres import conectar, IDS
    with conectar() as conn:
        mantener(conn, IDS, *ventana(), aplicar=False)
