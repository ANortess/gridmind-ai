# Backend de GridMind AI

## 1. Objetivo y tecnologías

El backend proporciona una **API HTTP FastAPI** que consulta los datos almacenados en PostgreSQL, coordina la generación/lectura de predicciones y expone estadísticas para el frontend React. El código vive principalmente en `ml-service/src/` y se inicia con `uvicorn api:app` desde ese directorio.

**Tecnologías relevantes:** Python 3.11, FastAPI, Uvicorn, PostgreSQL, controlador `psycopg2`, scikit-learn/joblib y zona horaria `Europe/Madrid` para presentar fechas al usuario. Los instantes históricos se mantienen en UTC en los cálculos.

## 2. Módulos y responsabilidades

| Archivo | Función |
|---|---|
| `api.py` | Aplicación FastAPI principal, configuración CORS y rutas de predicción |
| `dashboard_api.py` | KPIs, series horarias y seguimiento de predicciones |
| `indicadores_api.py` | Consultas y zonas disponibles de indicadores |
| `geografia_api.py` | Comparación de precios SPOT y generación entre zonas |
| `pipeline_api.py` | Consulta del estado y disparo explícito del pipeline local |
| `predecir.py` | Lectura de datos, modelo Ridge y emisión/caché de pronósticos |
| `limpieza_predicciones.py` | Política de conservación de archivos de predicción |
| `modelo_semanal.py` | Funcionalidad complementaria de resumen/pronóstico semanal |

Las rutas deben consultarse en `/docs` y `/openapi.json`, que reflejan la versión efectiva del código ejecutado.

## 3. Endpoints representativos

| Método | Ruta | Uso | Observaciones |
|---|---|---|---|
| GET | `/dashboard/resumen?dias=7` | Precio SPOT y KPIs | Consulta a PostgreSQL |
| GET | `/dashboard/serie-horaria?...` | Histórico agregado por indicador/zona | Utilizado por Análisis y Explorar |
| GET | `/geografia/comparacion?geo_ids=3&geo_ids=1&dias=7` | Precio por países | Horas UTC comunes |
| GET | `/geografia/generacion/zonas?indicador_id=10037` | Provincias con datos | Nombres desde metadatos locales |
| GET | `/geografia/generacion/comparacion?indicador_id=10037&geo_ids=22&geo_ids=23&dias=7` | Generación territorial | Compara 2–3 zonas |
| GET | `/predicciones?fecha=YYYY-MM-DD` | Pronóstico diario | Puede generar archivo si no existe |
| GET | `/predicciones/seguimiento?fecha=YYYY-MM-DD` | Predicho frente a real | Depende de la disponibilidad de observaciones |
| GET | `/sistema/pipeline/estado` | Estado del proceso | Consulta sin lanzamiento |
| POST | `/sistema/pipeline` | Lanzamiento manual | Operación con efectos de escritura; requiere control de acceso |

En `dashboard_api.py` e `indicadores_api.py` hay más endpoints. No asumir que todas las rutas de predicción son exclusivamente de lectura: algunas pueden escribir un JSON nuevo aunque utilicen GET.

## 4. Conexión a PostgreSQL

`predecir.conectar_postgres()` utiliza estas variables:

```dotenv
PGHOST=localhost
PGPORT=5432
PGDATABASE=gridmind_ai
PGUSER=postgres
PGPASSWORD=...
```

La implementación actual importa **`psycopg2`** y ejecuta `SET TIME ZONE 'UTC'` al abrir la conexión. Por ello, **`psycopg2-binary` debe estar instalado** en los entornos que ejecuten estos módulos; `psycopg[binary]` (psycopg v3) no lo sustituye. Verificar que `requirements.txt` y `requirements-docker.txt` reflejan esa dependencia.

En Compose, `PGHOST` se sobreescribe como `host.docker.internal` para acceder al servidor PostgreSQL del anfitrión Windows. La configuración de red y autenticación de PostgreSQL debe permitir esa conexión.

## 5. Agregación, unidades y geografía

- **SPOT (indicador 600):** comparaciones de precios expresadas en `€/MWh` entre España (3), Portugal (1), Francia (2), Alemania (8826), Bélgica (8827) y Países Bajos (8828).
- **Generación 10037 y 10043:** valores históricos asociados a provincias/ámbitos de e·sios. Las consultas de comparación agrupan por hora UTC y calculan `AVG(valor)` cuando existen múltiples observaciones en la hora.
- **Horas comunes:** se conservan solo instantes para los que todas las zonas elegidas tienen un valor. Las medias y extremos del resumen se calculan sobre esos mismos instantes.
- **Nombres territoriales:** se leen de `data/processed/reports/metadatos_generacion.json`, obtenido de la API oficial de e·sios. Por ejemplo, Geo 22 = Almería, Geo 23 = Cádiz y Geo 31 = Madrid.
- **Magnitud frente a unidad:** los metadatos identifican la magnitud «Energía», pero no se ha documentado inequívocamente la unidad del campo almacenado. La API puede devolver `unidad: null`: no sustituir por MWh por suposición.

Se comprobó una medición eólica de Almería a las `2026-10-31 22:00 UTC`: PostgreSQL **23.007** y API e·sios **23.007** (diferencia numérica 0). Esto valida esa observación, no la unidad de todas las series.

## 6. Inferencia y persistencia

El modelo principal se publica como `ml-service/models/modelo_final.joblib`. `predecir.py` calcula las predicciones de 24 horas y guarda `prediccion_YYYY-MM-DD.json` en `ml-service/predictions/diario/`. Si ya existe un pronóstico para ese objetivo, se reutiliza el archivo y se conserva la versión original para que su evaluación posterior no cambie.

El seguimiento usa predicciones almacenadas y precios reales disponibles; el histórico demo puede estar en `ml-service/reports/demo/`. No confundir la predicción conservada con una predicción recalculada después de conocer el precio real.

## 7. Seguridad y operación

- La API está pensada para desarrollo/uso local; no exponer directamente el servicio en Internet sin autenticación, protección de endpoints con escritura y restricciones de red.
- `pipeline_api.py` contempla restricciones de origen/cliente para el lanzamiento local. **Hay que comprobar sus reglas si se accede mediante Nginx**: un proxy puede modificar la IP vista por FastAPI y bloquear el POST. El arranque del pipeline **no se ha validado dentro de Docker**.
- El contenedor dispone de volúmenes para predicciones y metadatos, pero no hay garantía de que todos los scripts batch dispongan de los archivos/fuentes necesarios dentro de la imagen.
- Los cambios de configuración en `.env` requieren reiniciar o recrear el servicio correspondiente.

## 8. Comprobaciones útiles

```powershell
cd ml-service/src
uvicorn api:app --host 127.0.0.1 --port 8000 --reload
# En otra terminal:
Invoke-RestMethod 'http://127.0.0.1:8000/dashboard/resumen?dias=1'
```

[Documentación](../README.md) · [README principal](../../README.md)
