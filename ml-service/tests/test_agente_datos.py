"""Pruebas reproducibles: no necesitan PostgreSQL, Gemini ni conexión a Internet."""

import json
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from agente_api import router
from agente_datos import DatosInvalidos, DatosNoDisponibles, prediccion_manana, prediccion_semanal

HOY = date(2026, 12, 3)
OBJETIVO = HOY + timedelta(days=1)


def _fila(hora, semanal=False):
    instante = datetime.combine(OBJETIVO, time.min, timezone.utc) + timedelta(hours=hora)
    campo = "precio_estimado_eur_mwh" if semanal else "precio_estimado"
    fila = {"fecha_hora_utc": instante.isoformat(), campo: float(20 + hora)}
    if semanal:
        fila["dia_horizonte"] = hora // 24 + 1
    return fila


def _guardar(base, diario=True, semanal=True):
    if diario:
        ruta = base / "diario" / f"prediccion_{OBJETIVO}.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({
            "fecha_objetivo_utc": str(OBJETIVO), "modelo": "Ridge", "unidad": "EUR/MWh",
            "predicciones": [_fila(i) for i in range(24)],
        }), encoding="utf-8")
    if semanal:
        ruta = base / "semanal" / f"prediccion_semanal_{OBJETIVO}.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({
            "primer_dia_utc": str(OBJETIVO), "ultimo_dia_utc": str(OBJETIVO + timedelta(days=6)),
            "unidad": "EUR/MWh", "predicciones": [_fila(i, True) for i in range(168)],
        }), encoding="utf-8")


def test_diario_24_horas_y_minimo_maximo(tmp_path):
    _guardar(tmp_path)
    resultado = prediccion_manana(hoy=HOY, base=tmp_path)
    assert resultado["estado"] == "disponible"
    assert resultado["resumen"]["numero_horas"] == 24
    assert resultado["resumen"]["precio_medio"] == 31.5
    assert resultado["resumen"]["precio_minimo"] == 20.0
    assert resultado["resumen"]["precio_maximo"] == 43.0
    assert resultado["resumen"]["hora_maxima_utc"].startswith("2026-12-04T23:00:00")


def test_semana_168_horas_y_siete_dias(tmp_path):
    _guardar(tmp_path)
    resultado = prediccion_semanal(hoy=HOY, base=tmp_path)
    assert resultado["resumen_semana"]["numero_horas"] == 168
    assert len(resultado["dias"]) == 7
    assert resultado["dias"][0]["numero_horas"] == 24
    assert resultado["dias"][6]["fecha_objetivo_utc"] == "2026-12-10"
    assert "detalle_dia" not in resultado


def test_semana_seleccion_de_dia_3(tmp_path):
    _guardar(tmp_path)
    resultado = prediccion_semanal(dia_horizonte=3, hoy=HOY, base=tmp_path)
    assert resultado["detalle_dia"]["dia_horizonte"] == 3
    assert len(resultado["detalle_dia"]["horas"]) == 24
    assert resultado["detalle_dia"]["horas"][0]["fecha_hora_utc"].startswith("2026-12-06T00:00:00")


def test_ausencia_de_archivo_no_provoca_inferencia(tmp_path):
    with pytest.raises(DatosNoDisponibles):
        prediccion_manana(hoy=HOY, base=tmp_path)
    with pytest.raises(DatosNoDisponibles):
        prediccion_semanal(hoy=HOY, base=tmp_path)
    assert list(tmp_path.rglob("*")) == []


def test_archivo_diario_incompleto_se_rechaza(tmp_path):
    _guardar(tmp_path)
    archivo = tmp_path / "diario" / f"prediccion_{OBJETIVO}.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    datos["predicciones"].pop()
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(DatosInvalidos, match="24"):
        prediccion_manana(hoy=HOY, base=tmp_path)


def test_archivo_semanal_con_horizonte_erroneo_se_rechaza(tmp_path):
    _guardar(tmp_path)
    archivo = tmp_path / "semanal" / f"prediccion_semanal_{OBJETIVO}.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    datos["predicciones"][50]["dia_horizonte"] = 1
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(DatosInvalidos, match="horizonte"):
        prediccion_semanal(hoy=HOY, base=tmp_path)


def test_precio_no_finito_se_rechaza(tmp_path):
    _guardar(tmp_path)
    archivo = tmp_path / "diario" / f"prediccion_{OBJETIVO}.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    datos["predicciones"][0]["precio_estimado"] = float("nan")
    archivo.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(DatosInvalidos, match="no finitos"):
        prediccion_manana(hoy=HOY, base=tmp_path)


def test_horizonte_fuera_de_rango(tmp_path):
    with pytest.raises(ValueError):
        prediccion_semanal(dia_horizonte=8, hoy=HOY, base=tmp_path)


def test_api_estado_y_configuracion_sin_clave(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = FastAPI()
    app.include_router(router)
    cliente = TestClient(app)
    r = cliente.get("/agente/estado")
    assert r.status_code == 200 and r.json()["configurado"] is False
    r = cliente.post("/agente/preguntar", json={"pregunta": "Precio previsto para mañana"})
    assert r.status_code == 503


def test_api_limite_pregunta(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = FastAPI()
    app.include_router(router)
    cliente = TestClient(app)
    r = cliente.post("/agente/preguntar", json={"pregunta": "x" * 601})
    assert r.status_code == 422


def test_spot_historico_solo_lectura_y_parametros(monkeypatch):
    from decimal import Decimal
    from types import SimpleNamespace
    from agente_datos import spot_fecha

    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def execute(self, sql, params):
            assert sql.lstrip().startswith("SELECT")
            assert "GROUP BY" in sql and params[:2] == (600, 3)
            assert params[2].isoformat().startswith("2026-05-29")
        def fetchall(self):
            return [(datetime(2026, 5, 29, 0, tzinfo=timezone.utc), Decimal("32.5"), 4)]

    class Conexion:
        def __init__(self):
            self.en_transaccion = True  # SET TIME ZONE abre transaccion en predecir.py
            self.commits = 0
        def commit(self):
            self.commits += 1
            self.en_transaccion = False
        def set_session(self, *, readonly):
            assert self.en_transaccion is False, "set_session requiere cerrar la transaccion anterior"
            assert readonly is True
        def cursor(self): return Cursor()
        def close(self): pass

    conexion = Conexion()
    monkeypatch.setitem(sys.modules, "predecir", SimpleNamespace(conectar_postgres=lambda: conexion))
    respuesta = spot_fecha("2026-05-29")
    assert conexion.commits == 1
    assert respuesta["tipo"] == "spot_historico_real"
    assert respuesta["horas"][0]["precio_real_eur_mwh"] == 32.5
    assert respuesta["resumen"]["numero_horas"] == 1


@pytest.mark.parametrize("fecha", ["2026-13-40", "malformada", "2026-5-29"])
def test_spot_fecha_invalida(fecha):
    from agente_datos import spot_fecha
    with pytest.raises(ValueError):
        spot_fecha(fecha)


def test_spot_no_acepta_futuro():
    from agente_datos import spot_fecha
    with pytest.raises(DatosNoDisponibles):
        spot_fecha("2099-01-01")
