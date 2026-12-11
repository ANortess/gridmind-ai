# GridMind AI

**Plataforma de ingeniería de datos, análisis energético y predicción horaria del precio SPOT español.**

Trabajo Fin de Máster (TFM) · Proyecto académico

GridMind AI integra datos de **e·sios / Red Eléctrica**, una base de datos **PostgreSQL**, servicios **FastAPI**, visualizaciones **React + Vite** y modelos de regresión **Ridge** para explorar el mercado eléctrico y generar predicciones experimentales.

La plataforma incorpora un pipeline de tratamiento de datos, seguimiento de predicciones, análisis geográfico, comparaciones energéticas y un asistente conversacional basado en **Gemini y LangGraph**.

---

## 1. Funcionalidades principales

- **Inicio:** visualizar indicadores y evolución reciente del precio mayorista SPOT de España.
- **Análisis energético:** explorar precios, demanda y generación por indicador y periodo.
- **Explorar datos:** consultar los 12 indicadores energéticos seleccionados, sus series históricas y sus ámbitos geográficos desde PostgreSQL.
- **Geografía energética:** comparar precios de distintos países y generación medida de diferentes territorios.
- **Predicciones:** generar o recuperar pronósticos diarios de 24 horas, consultar previsiones semanales de siete días, comparar predicciones con precios realizados y consultar evaluaciones históricas.
- **Evaluación de ahorro potencial:** comparar las horas más económicas recomendadas por Ridge con un horario fijo, medir aciertos y analizar los resultados obtenidos con precios SPOT reales.
- **GridMind Assistant:** consultar mediante lenguaje natural información energética disponible en las fuentes del proyecto, incluyendo históricos, indicadores, zonas geográficas, comparaciones y predicciones ya almacenadas.

El asistente utiliza Gemini y LangGraph para interpretar preguntas y seleccionar herramientas de consulta controladas. Trabaja en modo de solo lectura: no genera nuevas predicciones, no modifica PostgreSQL y no ejecuta el pipeline.

Los precios SPOT se expresan en **€/MWh** y no equivalen a la factura eléctrica final. Algunas series de generación mantienen una unidad física pendiente de verificación documental: no se etiquetan como MWh sin respaldo suficiente.

## 2. Arquitectura

```text
                  e·sios / Red Eléctrica
                           |
                           v
                   Scripts de ingesta
                limpieza y transformación
                           |
                           v
                       PostgreSQL
                           |
                +----------+----------+
                |                     |
                v                     v
             FastAPI             Pipeline + Ridge
                |                     |
                |               Predicciones JSON
                |                diarias/semanales
                |                     |
                +----------+----------+
                           |
                       FastAPI API
                           |
                +----------+----------+
                |                     |
                v                     v
            React + Vite        GridMind Assistant
                |                     |
                v                     v
               Nginx           Gemini + LangGraph
                                      |
                               Herramientas de
                               consulta controlada
                               y solo lectura
```

**Infraestructura Docker:**

- Frontend: React servido mediante Nginx.
- Backend: FastAPI.
- PostgreSQL: servicio existente fuera de Docker Compose.

La imagen Docker de la API no contiene los 10 millones de mediciones: se conecta a un PostgreSQL previamente configurado y poblado.

El repositorio incluye el modelo publicado (`modelo_final.joblib`) y los metadatos geográficos necesarios para la demostración, pero no los históricos masivos.

## 3. Estructura del proyecto

```text
TFM/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── data/
│   └── processed/
│       └── reports/
│
├── docs/
│   ├── README.md
│   ├── guias/
│   │   ├── README_BACKEND.md
│   │   ├── README_FRONTEND.md
│   │   ├── README_DOCKER.md
│   │   ├── README_DATOS_MODELO.md
│   │   ├── README_AGENTE_IA.md
│   │   ├── README_CALIDAD_OPERACION.md
│   │   └── README_INCIDENCIAS_DECISIONES.md
│   │
│   ├── imagenes/
│   │   ├── README.md
│   │   ├── capturas_finales/
│   │   └── mockups/
│   │
│   └── entregas/
│       ├── 02/
│       ├── 03/
│       └── 04/
│
├── frontend/
│   ├── src/
│   └── README.md
│
├── ml-service/
│   ├── README.md
│   ├── models/
│   ├── notebooks/
│   ├── predictions/
│   ├── reports/
│   ├── src/
│   └── tests/
│
├── scripts/
│   ├── README.md
│   └── scripts operativos
│
├── compose.yaml
├── Dockerfile.api
├── Dockerfile.frontend
├── nginx.conf
├── .dockerignore
├── .env.example
├── requirements.txt
└── requirements-docker.txt
```

Cada directorio dispone de una responsabilidad diferenciada:

| Directorio | Responsabilidad |
|---|---|
| `data/` | Datos y resultados procesados. |
| `docs/` | Documentación técnica, entregas y evidencias visuales. |
| `frontend/` | Aplicación web desarrollada con React y Vite. |
| `ml-service/` | Modelos, predicciones, API, agente y pruebas. |
| `scripts/` | Ingesta, transformación, auditoría, automatización y evaluación del ahorro potencial. |
| `.github/` | Automatización de validaciones mediante GitHub Actions. |

## 4. Inicio rápido: Docker

### Requisitos

- Docker Desktop con motor Linux.
- PostgreSQL previamente cargado y accesible.
- Archivo `.env` con las credenciales locales.
- Clave de Gemini si se desea utilizar GridMind Assistant.

### Configuración

1. Copiar `.env.example` a `.env`.
2. Configurar las variables necesarias para PostgreSQL:
   - `PGHOST`
   - `PGPORT`
   - `PGDATABASE`
   - `PGUSER`
   - `PGPASSWORD`
3. En Compose se configura `PGHOST=host.docker.internal` para acceder al PostgreSQL del equipo anfitrión.
4. Para habilitar el agente, configurar también `GEMINI_API_KEY` y `GEMINI_MODEL` en el entorno del backend.

**Importante:** nunca introducir credenciales privadas en React ni publicar el archivo `.env` en GitHub.

### Arranque

Desde la raíz del proyecto:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

### Acceso a los servicios

| Servicio | Dirección |
|---|---|
| Frontend | http://localhost:8080 |
| Swagger FastAPI | http://localhost:8001/docs |
| Estado del agente | http://localhost:8080/agente/estado |

Para detener los servicios:

```powershell
docker compose down
```

Docker Compose se ha probado con frontend React/Nginx, API FastAPI y consultas al PostgreSQL local.

No se ha validado una reconstrucción automática de la base ni la ejecución del pipeline dentro del contenedor.

Consulta la [guía de Docker](docs/guias/README_DOCKER.md).

## 5. GridMind Assistant

GridMind Assistant es el módulo conversacional de la plataforma, desarrollado a partir de los conocimientos del módulo de agentes de IA del máster.

### Tecnologías principales

- **Gemini:** interpretación del lenguaje natural y generación de respuestas.
- **LangChain:** integración del modelo y las herramientas.
- **LangGraph:** flujo de ejecución y gestión del contexto conversacional.
- **FastAPI:** exposición del agente mediante endpoints.
- **React:** interfaz conversacional integrada en GridMind AI.

### Fuentes de información disponibles

- Catálogo de los 12 indicadores energéticos.
- Históricos de indicadores almacenados en PostgreSQL.
- Ámbitos geográficos disponibles por indicador.
- Comparaciones territoriales de generación medida.
- Comparaciones internacionales de precios SPOT.
- Predicciones experimentales diarias y semanales previamente almacenadas.

El agente utiliza herramientas controladas para consultar las fuentes existentes. No dispone de navegación web libre, no ejecuta SQL arbitrario, no modifica los datos y no genera predicciones nuevas.

Se utiliza recuperación determinista mediante herramientas en lugar de una base vectorial ChromaDB, ya que las fuentes principales son datos estructurados y mediciones numéricas donde es importante conservar la precisión de fechas y valores.

La memoria conversacional utiliza `InMemorySaver`, por lo que el contexto se conserva durante la ejecución del proceso, pero se pierde al reiniciar el backend.

La disponibilidad del asistente depende de la conexión, configuración y cuota del servicio Gemini.

Consulta la [guía de arquitectura y operación del agente](docs/guias/README_AGENTE_IA.md).

## 6. Inferencia y seguimiento

El modelo **Ridge V1** fue elegido tras comparar alternativas Ridge, XGBoost, LightGBM y un baseline mediante evaluación temporal.

La inferencia diaria produce una previsión de 24 horas para un día objetivo, almacenada en:

`ml-service/predictions/diario/`

También existe una previsión semanal multihorizonte de siete días, almacenada en:

`ml-service/predictions/semanal/`

El seguimiento compara las predicciones almacenadas con los valores reales disponibles. Las predicciones históricas se conservan para evitar alterar evaluaciones posteriores.

El pipeline (`scripts/pipeline.py`) encadena las fases de datos y la generación o recuperación de la predicción del día siguiente.

Existe una configuración opcional para programarlo diariamente a las 02:00 mediante Windows (`scripts/ejecutar_diario.cmd`, `scripts/programar_pipeline.ps1`), no activada por defecto. No implica reentrenar Ridge cada noche.

### Evaluación del ahorro potencial

GridMind AI incorpora una evaluación experimental de la utilidad práctica de sus predicciones, más allá de las métricas tradicionales de error.

El evaluador (`scripts/evaluar_ahorro.py`) compara la hora de consumo recomendada por Ridge con una estrategia sencilla de horario fijo, utilizando los precios SPOT reales registrados posteriormente.

Esta evaluación permite analizar:

- **Acierto de la hora más barata:** frecuencia con la que Ridge identifica correctamente la hora de menor precio.
- **Acierto entre las tres horas más baratas:** capacidad de seleccionar una hora económicamente favorable.
- **Ahorro potencial:** diferencia de coste frente a consumir siempre a una hora fija.
- **Precios negativos:** resultados separados para los días con y sin precios SPOT negativos.

Para facilitar el seguimiento, las predicciones se conservan en `ml-service/predictions/historico_evaluacion/`, separando el archivo histórico de la carpeta operativa sujeta a limpieza.

La evaluación utiliza un escenario configurable de consumo flexible, expresado en kWh, y calcula únicamente el componente mayorista de energía, sin representar el ahorro final de una factura eléctrica.

**Estado actual:** el evaluador está implementado y genera informes en `ml-service/reports/evaluacion_ahorro/`. Los primeros resultados corresponden a una muestra de dos días, insuficiente para obtener conclusiones generales. Está previsto ampliar la evaluación con nuevas semanas de predicciones y verificar la trazabilidad temporal de los modelos.

Para ejecutarlo desde la raíz del proyecto:

```powershell
python scripts/evaluar_ahorro.py
```

## 7. Validación y reproducibilidad

### Pruebas Python

Desde la raíz:

```powershell
python -m pytest ml-service/tests -q
```

### Validación del frontend

Desde `frontend/`:

```powershell
npm ci
npm run build
```

### Integración continua

El workflow `.github/workflows/ci.yml` está preparado para validar:

- Sintaxis Python.
- Pruebas automatizadas.
- Construcción del frontend React.
- Imágenes Docker.

El resultado de CI debe comprobarse en la pestaña **Actions de GitHub**; disponer del workflow no implica que todas sus ejecuciones hayan pasado.

## 8. Documentación

La documentación se organiza en manuales técnicos, documentación de módulos, evidencias académicas y capturas de la aplicación.

### Manuales técnicos

| Documento | Descripción |
|---|---|
| [Documentación técnica](docs/README.md) | Índice general de documentación y entregas. |
| [Backend](docs/guias/README_BACKEND.md) | FastAPI, PostgreSQL y endpoints. |
| [Frontend](docs/guias/README_FRONTEND.md) | React, componentes y visualizaciones. |
| [Docker](docs/guias/README_DOCKER.md) | Contenedores, Compose y Nginx. |
| [Datos y modelo](docs/guias/README_DATOS_MODELO.md) | Pipeline, datos y Ridge. |
| [Agente IA](docs/guias/README_AGENTE_IA.md) | Arquitectura, herramientas y funcionamiento de GridMind Assistant. |
| [Calidad y operación](docs/guias/README_CALIDAD_OPERACION.md) | Tests, CI y automatización. |
| [Incidencias y decisiones](docs/guias/README_INCIDENCIAS_DECISIONES.md) | Problemas, soluciones y decisiones técnicas. |

### Documentación de módulos

| Documento | Descripción |
|---|---|
| [Servicio ML](ml-service/README.md) | Modelos, predicciones, informes, módulos Python y pruebas. |
| [Scripts operativos](scripts/README.md) | Ingesta, transformación, auditoría y automatización. |
| [Frontend](frontend/README.md) | Instrucciones y configuración del frontend. |

### Evidencias visuales y académicas

| Recurso | Descripción |
|---|---|
| [Galería de capturas](docs/imagenes/README.md) | Recorrido visual por las funcionalidades de GridMind AI. |
| [Entregas académicas](docs/README.md) | Organización de las entregas del máster y documentación asociada. |

## 9. Limitaciones y alcance

- PostgreSQL contiene datos locales no distribuidos con el repositorio. Para reproducir las visualizaciones completas hay que provisionar e importar los datos.
- Las unidades de determinadas series de generación y la disponibilidad temporal de algunos territorios requieren cautela interpretativa.
- Docker permite desplegar los dos servicios web; el proceso batch de datos y predicciones está implementado en Python, pero su ejecución programada en Windows se entrega preparada, no registrada.
- Las predicciones de Ridge son experimentales. Su precisión varía por periodo y los resultados históricos no garantizan el comportamiento futuro.
- GridMind Assistant depende de Gemini y de la disponibilidad de sus servicios y cuotas. Sus respuestas deben contrastarse con las fuentes cuando se utilicen para análisis.
- La memoria del agente es temporal y la API no incorpora autenticación de usuarios. La configuración actual está orientada a una demostración académica local, no a una exposición pública sin medidas adicionales de seguridad.

---

**GridMind AI · Trabajo Fin de Máster**

Proyecto académico de ingeniería de datos, análisis energético, aprendizaje automático y agentes de inteligencia artificial.

Fuentes principales: e·sios / Red Eléctrica y PostgreSQL.