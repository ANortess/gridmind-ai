
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "ml-service" / "src"
sys.path.insert(0, str(SRC))

from geografia_api import fecha_iso, INDICADORES_GENERACION, obtener_nombres_generacion
from fastapi.testclient import TestClient
from api import app


def test_indicadores_generacion():
    assert 10037 in INDICADORES_GENERACION
    assert 10043 in INDICADORES_GENERACION
    assert INDICADORES_GENERACION[10037] == "Generación eólica medida"


def test_fecha_iso():
    from datetime import datetime, timezone
    fecha = datetime(2026, 10, 31, 22, 0, tzinfo=timezone.utc)
    assert fecha_iso(fecha) == "2026-10-31T22:00:00+00:00"


def test_nombres_oficiales():
    nombres = obtener_nombres_generacion(10037)
    assert nombres[22] == "Almería"
    assert nombres[23] == "Cádiz"
    assert nombres[31] == "Madrid"


def test_modelo_ridge_presente():
    modelo = ROOT / "ml-service" / "models" / "modelo_final.joblib"
    assert modelo.is_file()
    assert modelo.stat().st_size > 0


def test_openapi():
    cliente = TestClient(app)
    respuesta = cliente.get("/openapi.json")
    assert respuesta.status_code == 200
    assert respuesta.json()["info"]["title"] == "GridMind AI API"


def test_metadatos_json():
    archivo = ROOT / "data" / "processed" / "reports" / "metadatos_generacion.json"
    assert archivo.exists()
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    assert "10037" in datos and "10043" in datos
    assert len(datos["10037"]["zonas"]) > 0


@pytest.mark.parametrize("indicador", [10037, 10043])
def test_nombres_en_ambos_indicadores(indicador):
    nombres = obtener_nombres_generacion(indicador)
    assert nombres[22] == "Almería"
    assert nombres[23] == "Cádiz"
