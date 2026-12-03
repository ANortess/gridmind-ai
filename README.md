# GridMind AI

**Plataforma de ingeniería de datos, análisis energético y predicción horaria del precio SPOT español.**
Trabajo Fin de Máster (TFM) · Proyecto académico

GridMind AI integra datos de **e·sios / Red Eléctrica**, una base de datos **PostgreSQL**, servicios **FastAPI**, visualizaciones **React + Vite** y un modelo de regresión **Ridge** para explorar el mercado eléctrico y generar predicciones diarias. Incorpora un pipeline de tratamiento de datos, seguimiento de predicciones y una propuesta de automatización operativa.

## Qué permite hacer

- **Inicio:** visualizar indicadores y evolución reciente del precio mayorista SPOT de España.
- **Análisis energético:** explorar precios, demanda y generación por indicador y periodo.
- **Explorar datos:** consultar series históricas y sus ámbitos geográficos desde PostgreSQL.
- **Geografía energética:** comparar precios de distintos países y generación medida de diferentes territorios.
- **Predicciones:** generar o recuperar un pronóstico de 24 horas, compararlo con precios realizados y consultar evaluaciones históricas.

Los precios SPOT se expresan en **€/MWh** y no equivalen a la factura eléctrica final. Algunas series de generación mantienen una **unidad física pendiente de verificación documental**: no se etiquetan como MWh sin respaldo suficiente.

## Arquitectura resumida

```text
          e·sios (datos y metadatos)
                     |
          scripts/ (ingesta, auditoría,
           limpieza, transformación)
                     |
             PostgreSQL local
                 /       \
       FastAPI (lectura)  Pipeline + Ridge
                 \       /
              Predicciones JSON
                     |
          FastAPI (API de consulta)
                     |
           React + Vite / Nginx

  Docker Compose: frontend (Nginx) + API
  PostgreSQL: servicio existente fuera de Compose
```

La imagen Docker de la API **no contiene los 10 millones de mediciones**: se conecta a un PostgreSQL previamente configurado y poblado. El repositorio incluye el modelo publicado (`modelo_final.joblib`) y los metadatos geográficos necesarios para la demostración, pero no los históricos masivos.

## Estructura

```text
TFM/
├── .github/workflows/ci.yml      # Validaciones en push y pull request
├── data/                         # Capas raw, silver, gold, metadatos
├── docs/
│   ├── README.md                 # Índice de documentación
│   ├── guias/                    # Manuales técnicos
│   ├── entregas/02, 03, 04/      # Entregas académicas previas
│   └── imagenes/                 # Capturas y mockups
├── frontend/                     # React, Vite, Recharts
├── ml-service/
│   ├── models/                   # Artefacto Ridge publicado
│   ├── predictions/              # Predicciones diarias y semanales
│   ├── reports/                  # Informes de evaluación
│   ├── src/                      # FastAPI, inferencia y seguimiento
│   └── tests/                    # Pruebas Python
├── scripts/                      # Ingesta, pipeline y programación
├── compose.yaml                 # Frontend + API, sin otro PostgreSQL
├── Dockerfile.api
├── Dockerfile.frontend
├── nginx.conf
├── .env.example
├── requirements.txt
└── requirements-docker.txt
```

## Inicio rápido: Docker

**Requisitos:** Docker Desktop con motor Linux, un PostgreSQL **ya cargado** y un archivo `.env` con las credenciales locales.

1. Copiar `.env.example` a `.env` y editarlo **sin publicar claves reales**. El servicio API utiliza `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` y `PGPASSWORD`; en Compose se fuerza `PGHOST=host.docker.internal` para acceder a la base del equipo anfitrión.
2. Desde la raíz del proyecto:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

3. Abrir **http://localhost:8080** (frontend) y **http://localhost:8001/docs** (Swagger FastAPI).
4. Detener con `docker compose down`.

> Docker Compose ha sido probado con frontend React/Nginx, API FastAPI y consultas de lectura al PostgreSQL local. **No** se ha validado una reconstrucción automática de la base ni la ejecución del pipeline dentro del contenedor. Consultar [guía de Docker](docs/guias/README_DOCKER.md).

## Ejecución local (desarrollo)

```powershell
# En un entorno Python 3.11 con dependencias instaladas:
python -m pip install -r requirements.txt
# Arrancar API desde su directorio:
cd ml-service/src
uvicorn api:app --host 127.0.0.1 --port 8000 --reload
```

En otra terminal, desde `frontend/`:

```powershell
npm ci
npm run dev
```

Frontend habitual: `http://localhost:5173`. La conexión local a FastAPI depende de `VITE_API_URL` o del valor por defecto configurado en `frontend/src/utils.js`. Es necesario configurar PostgreSQL; levantar la API no descarga automáticamente los datos históricos.

## Inferencia y seguimiento

El modelo **Ridge V1** fue elegido tras comparar alternativas Ridge, XGBoost, LightGBM y un baseline con evaluación temporal. La inferencia produce una previsión de 24 horas para un día objetivo, almacenada en `ml-service/predictions/diario/`. El seguimiento compara las predicciones almacenadas con los valores reales disponibles. Las predicciones históricas guardadas se conservan para evitar alterar evaluaciones posteriores.

El pipeline (`scripts/pipeline.py`) encadena las fases de datos y la generación o recuperación de la predicción del día siguiente. Existe una **configuración opcional** para programarlo diariamente a las 02:00 mediante Windows (`scripts/ejecutar_diario.cmd`, `scripts/programar_pipeline.ps1`), **no activada por defecto**. No implica reentrenar Ridge cada noche.

## Validación y reproducibilidad

```powershell
python -m pytest ml-service/tests -q
cd frontend
npm ci
npm run build
```

El workflow `.github/workflows/ci.yml` está preparado para validar sintaxis Python, tests, build React e imágenes Docker tras un push o pull request. **Su resultado en GitHub debe comprobarse en la pestaña Actions**; tener el archivo no significa que la CI ya haya pasado.

## Documentación

- [Índice técnico y entregas](docs/README.md)
- [Backend y endpoints](docs/guias/README_BACKEND.md)
- [Frontend](docs/guias/README_FRONTEND.md)
- [Docker y despliegue](docs/guias/README_DOCKER.md)
- [Datos, Ridge y trazabilidad](docs/guias/README_DATOS_MODELO.md)
- [Pruebas, CI y operación](docs/guias/README_CALIDAD_OPERACION.md)

## Limitaciones y alcance

- PostgreSQL contiene datos locales no distribuidos con el repositorio. Para reproducir las visualizaciones completas hay que provisionar e importar los datos.
- Las unidades de determinadas series de generación y la disponibilidad temporal de algunos territorios requieren cautela interpretativa.
- Docker permite desplegar los dos servicios web; el proceso batch de datos y predicciones está implementado en Python, pero su ejecución programada en Windows se entrega preparada, no registrada.
- La precisión del pronóstico varía por periodo; los resultados históricos no garantizan el comportamiento futuro.

**Uso académico.** GridMind AI es una demostración técnica y analítica, no una plataforma comercial ni una recomendación de contratación eléctrica.
