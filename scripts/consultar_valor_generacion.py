
import os
from pathlib import Path
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

TOKEN = next((os.getenv(k) for k in (
    "ESIOS_API_TOKEN", "ESIOS_TOKEN", "ESIOS_API_KEY",
    "API_KEY_ESIOS", "ESIOS_KEY", "API_TOKEN"
) if os.getenv(k)), None)

def main():
    if not TOKEN:
        raise RuntimeError("No se encontró el token de e·sios en .env")

    indicador, geo = 10037, 22
    objetivo = datetime(2026, 10, 31, 22, 0, tzinfo=timezone.utc)
    params = [
        ("start_date", "2026-10-31T21:00:00Z"),
        ("end_date", "2026-10-31T23:00:00Z"),
        ("geo_ids[]", str(geo)),
    ]
    headers = {
        "Accept": "application/json; application/vnd.esios-api-v1+json",
        "x-api-key": TOKEN,
    }

    try:
        r = requests.get(
            f"https://api.esios.ree.es/indicators/{indicador}",
            headers=headers, params=params, timeout=(10, 20)
        )
        r.raise_for_status()
    except requests.RequestException as exc:
        print(f"Consulta no completada: {exc}")
        return

    valores = r.json().get("indicator", {}).get("values", [])
    print(f"Indicador: {indicador} | Provincia: Almería | Registros: {len(valores)}")
    print("PostgreSQL: 23.007")
    encontrados = 0

    for item in valores:
        fecha = item.get("datetime_utc")
        if not fecha or int(item.get("geo_id", -1)) != geo:
            continue
        instante = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
        if instante == objetivo:
            encontrados += 1
            valor = float(item["value"])
            print(f"e·sios: {valor}")
            print(f"Diferencia: {abs(valor - 23.007):.6f}")

    if not encontrados:
        print("No se encontró una medición exacta a las 22:00 UTC.")
        print("Muestra de registros:", valores[:3])

if __name__ == "__main__":
    main()
