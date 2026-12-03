import sys
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import agente_datos as datos


def test_catalogo_incluye_los_12_indicadores():
    resultado = datos.listar_indicadores()
    assert resultado["total"] == 12
    assert {x["indicador_id"] for x in resultado["indicadores"]} == set(datos.INDICADORES)


def test_periodo_historico_maximo_siete_dias():
    with pytest.raises(ValueError, match="máximo de 7"):
        datos._validar_periodo("2026-01-01", "2026-01-08")


def test_no_acepta_indicador_fuera_catalogo():
    with pytest.raises(ValueError, match="catálogo"):
        datos.consultar_indicador(9999, "2026-01-01", "2026-01-01")


def test_comparacion_indicadores_no_acepta_bool():
    with pytest.raises(ValueError):
        datos.comparar_indicadores([600, True], "2026-01-01", "2026-01-01")


def test_comparacion_spot_solo_paises_admitidos():
    with pytest.raises(ValueError, match="Geo ID SPOT"):
        datos.comparar_precios_spot([3, 999], 7)


class CursorFake:
    def __init__(self, rows):
        self.rows = rows
        self.sql = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params):
        self.sql = sql
        self.params = params
        assert sql.lstrip().startswith("SELECT")
        assert "INSERT" not in sql.upper()
        assert "UPDATE" not in sql.upper()
        assert "DELETE" not in sql.upper()

    def fetchall(self):
        return self.rows


class ConexionFake:
    def __init__(self, rows):
        self.cursor_fake = CursorFake(rows)
        self.commits = 0
        self.readonly = False
        self.closed = False

    def commit(self):
        self.commits += 1

    def set_session(self, *, readonly):
        self.readonly = readonly

    def cursor(self):
        return self.cursor_fake

    def close(self):
        self.closed = True


def test_consulta_indicador_es_solo_lectura_y_devuelve_resumen(monkeypatch):
    filas = [
        (8741, datetime(2026, 5, 29, 0, tzinfo=timezone.utc), Decimal("50"), Decimal("45"), Decimal("55"), 4),
        (8741, datetime(2026, 5, 29, 1, tzinfo=timezone.utc), Decimal("60"), Decimal("58"), Decimal("62"), 4),
    ]
    conexion = ConexionFake(filas)
    monkeypatch.setitem(
        sys.modules,
        "predecir",
        SimpleNamespace(conectar_postgres=lambda: conexion),
    )

    resultado = datos.consultar_indicador(600, "2026-05-29", "2026-05-29", geo_id=8741)

    assert conexion.commits == 1
    assert conexion.readonly is True
    assert conexion.closed is True
    assert resultado["unidad"] == "EUR/MWh"
    assert resultado["resumen_por_zona"][0]["horas_con_datos"] == 2
    assert resultado["serie"][0]["valor_medio_horario"] == 50.0
    assert resultado["serie"][0]["zona"] == "España" or resultado["serie"][0]["zona"] == "Península"


def test_listar_zonas_usa_geo_ids_de_postgres(monkeypatch):
    filas = [
        (3, datetime(2026, 5, 29, 23, tzinfo=timezone.utc), 24),
        (1, datetime(2026, 5, 29, 23, tzinfo=timezone.utc), 24),
    ]
    conexion = ConexionFake(filas)
    monkeypatch.setitem(
        sys.modules,
        "predecir",
        SimpleNamespace(conectar_postgres=lambda: conexion),
    )

    resultado = datos.listar_zonas_indicador(600)
    assert {x["geo_id"] for x in resultado["zonas"]} == {1, 3}
    assert {x["nombre"] for x in resultado["zonas"]} == {"Portugal", "España"}
