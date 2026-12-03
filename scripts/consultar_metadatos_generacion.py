
#!/usr/bin/env python3
"""Consulta metadatos oficiales de generación, sin descargar series."""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

SALIDA = ROOT / "data/processed/reports/metadatos_generacion.json"
INDICADORES = (10037, 10043)

TOKEN = next((
    os.getenv(nombre) for nombre in (
        "ESIOS_API_TOKEN", "ESIOS_TOKEN",
        "ESIOS_API_KEY", "API_KEY_ESIOS",
        "ESIOS_KEY", "API_TOKEN",
    ) if os.getenv(nombre)
), None)


def main():
    if not TOKEN:
        raise RuntimeError(
            "No encuentro el token de e·sios en .env. "
            "Revisa el nombre de la variable utilizada por actualizar_datos.py."
        )

    headers = {
        "Accept": "application/json; application/vnd.esios-api-v1+json",
        "Content-Type": "application/json",
        "x-api-key": TOKEN,
    }

    resultado = {}

    for indicador_id in INDICADORES:
        url = f"https://api.esios.ree.es/indicators/{indicador_id}"
        respuesta = requests.get(
            url, headers=headers,
            params={"values": "false"},
            timeout=30,
        )
        respuesta.raise_for_status()

        indicador = respuesta.json()["indicator"]
        print(f"\n=== UNIDADES INDICADOR {indicador_id} ===")
        print("Campos disponibles:", list(indicador.keys()))
        for clave, valor in indicador.items():
            if any(palabra in clave.lower() for palabra in ("unit", "magnitud", "medida", "scale")):
                print(f"{clave}: {valor}")
        zonas = indicador.get("geos") or []
        magnitud = indicador.get("magnitud") or []

        resultado[str(indicador_id)] = {
            "nombre": indicador.get("name"),
            "magnitud": magnitud,
            "zonas": zonas,
        }

        print(f"\n=== INDICADOR {indicador_id} ===")
        print("Nombre:", indicador.get("name"))
        print("Magnitud:", magnitud)
        print("Zonas encontradas:", len(zonas))

        for zona in zonas:
            print(
                f"Geo {zona.get('geo_id')}: "
                f"{zona.get('geo_name')}"
            )

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nMetadatos guardados: {SALIDA}")
    print("PostgreSQL no ha sido modificado.")


if __name__ == "__main__":
    main()
