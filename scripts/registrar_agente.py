"""Integra el router nuevo en api.py sin reemplazar el backend existente.

Ejecutar desde TFM: python scripts/registrar_agente.py
Es idempotente y se detiene si no encuentra los puntos de inserción esperados.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "ml-service" / "src" / "api.py"
DATOS = API.read_bytes()
SEPARADOR = b"\r\n" if b"\r\n" in DATOS else b"\n"


def insertar(archivo, original, ancla, nuevo):
    if nuevo in original:
        print(f"Ya registrado: {nuevo.decode(errors='replace')}")
        return original
    if original.count(ancla) != 1:
        raise SystemExit(f"No se puede integrar automáticamente {archivo}: ancla ausente o duplicada.")
    return original.replace(ancla, ancla + SEPARADOR + nuevo, 1)


DATOS = insertar(API, DATOS, b"from geografia_api import router as geografia_router", b"from agente_api import router as agente_router")
DATOS = insertar(API, DATOS, b"app.include_router(geografia_router)", b"app.include_router(agente_router)")
if DATOS != API.read_bytes():
    API.write_bytes(DATOS)
    print("Router /agente registrado en ml-service/src/api.py")
else:
    print("Router ya registrado. No hay cambios.")
