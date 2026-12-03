# ML Service — GridMind AI

Servicio de machine learning y consulta de datos de GridMind AI.

Este directorio contiene los modelos predictivos, los artefactos generados durante su evaluación, las predicciones almacenadas, los módulos de procesamiento e inferencia, la API de consulta y las pruebas automatizadas del proyecto.

Su responsabilidad principal es proporcionar las capacidades de análisis y predicción energética de GridMind AI, manteniendo separados los modelos, los resultados y el código que los utiliza.

## 1. Estructura del directorio

```text
ml-service/
├── models/
│   ├── modelo_final.joblib
│   └── semanal/
│       ├── ridge_dia_1.joblib
│       ├── ridge_dia_2.joblib
│       ├── ridge_dia_3.joblib
│       ├── ridge_dia_4.joblib
│       ├── ridge_dia_5.joblib
│       ├── ridge_dia_6.joblib
│       └── ridge_dia_7.joblib
│
├── notebooks/
│   └── 01_eda.ipynb
│
├── predictions/
│   ├── diario/
│   └── semanal/
│
├── reports/
│   ├── demo/
│   └── semanal/
│
├── src/
│   ├── agente_api.py
│   ├── agente_datos.py
│   ├── agente_grafo.py
│   ├── analizar_errores.py
│   ├── api.py
│   ├── baseline.py
│   ├── dashboard_api.py
│   ├── entrenar_modelos.py
│   ├── geografia_api.py
│   ├── indicadores_api.py
│   ├── limpieza_predicciones.py
│   ├── modelo_semanal.py
│   ├── pipeline_api.py
│   └── predecir.py
│
└── tests/
    ├── test_agente_datos.py
    ├── test_agente_datos_extension.py
    └── test_gridmind.py
```

## 2. Modelos (`models/`)

Contiene los artefactos de machine learning entrenados y preparados para su utilización.

| Archivo | Responsabilidad |
|---|---|
| `modelo_final.joblib` | Modelo Ridge seleccionado para la predicción diaria. |
| `semanal/ridge_dia_1.joblib` | Modelo correspondiente al primer día del horizonte semanal. |
| `semanal/ridge_dia_2.joblib` | Modelo correspondiente al segundo día. |
| `semanal/ridge_dia_3.joblib` | Modelo correspondiente al tercer día. |
| `semanal/ridge_dia_4.joblib` | Modelo correspondiente al cuarto día. |
| `semanal/ridge_dia_5.joblib` | Modelo correspondiente al quinto día. |
| `semanal/ridge_dia_6.joblib` | Modelo correspondiente al sexto día. |
| `semanal/ridge_dia_7.joblib` | Modelo correspondiente al séptimo día. |

Los modelos semanales se mantienen separados para identificar cada horizonte de predicción.

Los artefactos `.joblib` deben tratarse como ficheros binarios de confianza: no se deben cargar modelos procedentes de fuentes desconocidas.

## 3. Exploración de datos (`notebooks/`)

Contiene los notebooks utilizados durante el análisis exploratorio.

- `01_eda.ipynb`: análisis exploratorio de datos (EDA).

Los notebooks permiten documentar experimentos y análisis sin mezclar ese trabajo con los módulos operativos de la aplicación.

## 4. Predicciones almacenadas (`predictions/`)

Conserva las predicciones generadas previamente.

### Predicciones diarias

`predictions/diario/`

Contiene los resultados diarios en formatos JSON y CSV.

Los archivos JSON almacenan la información estructurada utilizada por los servicios de consulta y por GridMind Assistant.

### Predicciones semanales

`predictions/semanal/`

Contiene las previsiones multihorizonte de siete días en formato JSON.

Cada archivo semanal contiene 168 registros horarios, distribuidos en siete jornadas de 24 horas.

**Importante:** las predicciones almacenadas son estimaciones experimentales. No representan precios reales publicados ni garantizan el comportamiento futuro del mercado.

GridMind Assistant consulta estos archivos existentes sin ejecutar nuevos entrenamientos ni generar predicciones.

## 5. Informes y evaluación (`reports/`)

Contiene los resultados de experimentos y evaluaciones de los modelos.

### Informes generales

Incluye:

- Métricas globales.
- Comparaciones entre modelos.
- Resultados del conjunto de test.
- Análisis de errores por hora, mes y rango de precios.
- Comparaciones entre valores reales y predichos.
- Visualizaciones de rendimiento y posibles problemas de overfitting.
- Resultados del baseline y experimentos de machine learning.

Entre los principales archivos se encuentran:

- `comparacion_final_test.csv`
- `comparacion_modelos_validacion.csv`
- `analisis_metricas_globales.csv`
- `analisis_errores_por_hora.csv`
- `analisis_errores_por_mes.csv`
- `analisis_errores_por_rango.csv`
- `experimento_ml.json`

También se conservan gráficos de evaluación en formato PNG.

### Informes de demostración (`reports/demo/`)

Contiene comparaciones y resultados preparados para las demostraciones del proyecto:

- Comparaciones de fechas concretas.
- Resumen de evaluación.
- Resultados de seguimiento.

### Informes semanales (`reports/semanal/`)

Contiene los resultados experimentales del modelo multihorizonte:

- `experimento_semanal.json`
- `metricas_semanales.csv`

## 6. Código fuente (`src/`)

Contiene los módulos Python del servicio.

### 6.1. API y consulta de datos

| Módulo | Responsabilidad |
|---|---|
| `api.py` | Aplicación principal FastAPI y registro de routers. |
| `dashboard_api.py` | Endpoints de información para el dashboard. |
| `indicadores_api.py` | Catálogo de indicadores y consultas históricas. |
| `geografia_api.py` | Consultas y comparaciones geográficas y territoriales. |
| `pipeline_api.py` | Endpoints relacionados con la operación del pipeline. |

### 6.2. Machine learning y predicciones

| Módulo | Responsabilidad |
|---|---|
| `baseline.py` | Modelo de referencia para evaluar el rendimiento predictivo. |
| `entrenar_modelos.py` | Entrenamiento y evaluación de modelos. |
| `modelo_semanal.py` | Lógica del modelo de predicción multihorizonte semanal. |
| `predecir.py` | Inferencia y operaciones de acceso a datos utilizadas por el servicio. |
| `limpieza_predicciones.py` | Tratamiento y validación de datos de predicción. |
| `analizar_errores.py` | Análisis de errores de las predicciones. |

### 6.3. Agente conversacional

GridMind Assistant incorpora Gemini y LangGraph para interpretar preguntas y consultar información existente del proyecto.

| Módulo | Responsabilidad |
|---|---|
| `agente_api.py` | Endpoints HTTP del asistente y validación de peticiones. |
| `agente_datos.py` | Fuentes de datos y consultas controladas. |
| `agente_grafo.py` | Grafo conversacional, integración con Gemini, herramientas y memoria. |

El agente trabaja bajo un enfoque de consulta de solo lectura.

Sus fuentes incluyen el catálogo de indicadores, los históricos disponibles, los ámbitos geográficos, las comparaciones energéticas y las predicciones almacenadas, según las herramientas habilitadas.

No debe ejecutar entrenamientos, modificar datos ni crear predicciones nuevas.

La arquitectura y las decisiones técnicas se explican con más detalle en:

`docs/guias/README_AGENTE.md`

## 7. Pruebas automatizadas (`tests/`)

El directorio contiene las pruebas del servicio.

| Archivo | Cobertura principal |
|---|---|
| `test_gridmind.py` | Pruebas generales de la aplicación, indicadores, geografía, artefactos y API. |
| `test_agente_datos.py` | Validación de fuentes, predicciones y consultas del agente. |
| `test_agente_datos_extension.py` | Pruebas adicionales del acceso y comportamiento de las fuentes del agente. |

Las pruebas unitarias del agente permiten comprobar sus contratos de datos sin depender necesariamente de Gemini ni de una conexión real a PostgreSQL.

### Ejecutar las pruebas

Desde la raíz del proyecto:

```powershell
python -m pytest ml-service/tests -q
```

## 8. Ejecución de la API

Desde la raíz del proyecto y con el entorno Python preparado:

```powershell
python -m uvicorn api:app --app-dir ml-service/src --reload --port 8000
```

La documentación interactiva de FastAPI estará disponible en:

`http://127.0.0.1:8000/docs`

En Docker, la API se ejecuta mediante el servicio definido en `compose.yaml`.

## 9. Relación con el resto del proyecto

El servicio ML forma parte de una arquitectura más amplia:

1. Los scripts gestionan la ingesta y transformación de datos.
2. PostgreSQL almacena las mediciones y los indicadores históricos.
3. Los modelos Ridge generan predicciones experimentales.
4. Los resultados se almacenan en `predictions/`.
5. FastAPI proporciona los endpoints de consulta.
6. React consume los endpoints y presenta los resultados.
7. GridMind Assistant permite consultar e interpretar los datos disponibles.

## 10. Criterios de mantenimiento

- No mezclar modelos entrenados con predicciones almacenadas.
- Conservar los resultados de evaluación para mantener la trazabilidad experimental.
- No sobrescribir predicciones históricas utilizadas en evaluaciones sin documentar el cambio.
- Mantener separados los resultados diarios y semanales.
- Ejecutar las pruebas tras modificar los módulos del servicio.
- No almacenar credenciales en el código fuente.
- Documentar los cambios relevantes de modelos, métricas y fuentes de datos.

---

**GridMind AI · Trabajo Fin de Máster**

Servicio de machine learning, predicción energética y consulta de datos.