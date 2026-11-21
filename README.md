# GridMind AI

**TFM — Predicción y análisis inteligente del mercado eléctrico español.**

GridMind AI es un proyecto de análisis y predicción del precio de la electricidad en España mediante técnicas de Data Engineering y Machine Learning.

Utiliza datos históricos publicados por **e·sios (Red Eléctrica)**, una arquitectura de procesamiento Bronze → Silver → Gold, almacenamiento en PostgreSQL y modelos predictivos entrenados con datos históricos.

El objetivo final es desarrollar una aplicación web que permita consultar precios históricos y estimaciones futuras del mercado eléctrico español.

## Estado actual del proyecto

| Componente | Estado |
|---|---|
| Descarga y actualización de datos e·sios | Implementado |
| Auditoría y limpieza de datos | Implementado |
| Arquitectura Bronze → Silver → Gold | Implementada |
| Pipeline de procesamiento | Implementado |
| Almacenamiento en PostgreSQL | Implementado en entorno local |
| Análisis exploratorio (EDA) | Completado |
| Dataset Gold para Machine Learning | Generado |
| Baseline de predicción | Implementado |
| Entrenamiento y comparación de modelos | Completado |
| Modelo seleccionado: Ridge Regression | Entrenado y evaluado |
| Análisis de errores | Completado |
| API y servicio de predicción | Pendiente |
| Interfaz web React | Pendiente |
| MLOps y despliegue | Pendiente |

## Entrega 02 — Datos y preparación

La Entrega 02 documenta el proceso de adquisición, limpieza, transformación y preparación de los datos.

**Documentación:** [02_datos_y_preparacion.md](docs/entregas/02/02_datos_y_preparacion.md)

Se desarrolló una demostración reproducible de la arquitectura Bronze → Silver → Gold utilizando indicadores del mercado eléctrico español.

Los indicadores principales utilizados fueron:

- **600:** Precio del mercado SPOT.
- **544:** Demanda eléctrica prevista.
- **542:** Generación solar fotovoltaica prevista.

La demostración permitió generar un dataset Gold inicial con variables temporales y retardos históricos.

Los scripts e informes correspondientes están organizados en `docs/entregas/02/`.

## Entrega 03 — Machine Learning

La Entrega 03 desarrolla una primera solución de regresión supervisada para predecir precios horarios del mercado eléctrico español.

**Documentación:** [03_machine_learning.md](docs/entregas/03/03_machine_learning.md)

### Dataset utilizado

El dataset Gold de Machine Learning se construyó a partir del histórico almacenado en PostgreSQL.

| Característica | Resultado |
|---|---|
| Periodo analizado | Noviembre de 2016 – noviembre de 2026 |
| Mediciones originales del precio | 137.735 |
| Registros horarios homogeneizados | 88.127 |
| Registros finales Gold | 87.768 |
| Variables predictoras | 18 |
| Resolución | Horaria |
| Variable objetivo | Precio SPOT español (€/MWh) |
| Horizonte experimental | Siguiente día UTC, 24 horas |

El dataset se dividió cronológicamente:

| Conjunto | Registros | Periodo |
|---|---:|---|
| Train | 70.248 | Noviembre de 2016 – noviembre de 2024 |
| Validation | 8.760 | Noviembre de 2024 – noviembre de 2025 |
| Test | 8.760 | Noviembre de 2025 – noviembre de 2026 |

Esta separación evita entrenar con observaciones del periodo de evaluación.

### Modelos evaluados

Se compararon ocho enfoques:

1. Baseline estacional combinado.
2. Ridge Regression.
3. Random Forest — profundidad 8.
4. Random Forest — profundidad 16.
5. XGBoost — profundidad 3.
6. XGBoost — profundidad 5.
7. XGBoost — profundidad 7.
8. LightGBM.

La selección se realizó mediante el menor **MAE en validación**.

### Resultados principales

**Modelo seleccionado: Ridge Regression.**

| Métrica en test | Baseline combinado | Ridge |
|---|---:|---:|
| MAE (€/MWh) | 25,4063 | **24,9343** |
| RMSE (€/MWh) | 36,2224 | **34,1450** |
| R² | 0,7583 | **0,7853** |
| MedAE (€/MWh) | 18,2106 | **18,1739** |
| Bias (€/MWh) | −0,3342 | +1,8183 |

Ridge redujo el MAE respecto al baseline un **5,53 % en validación** y un **1,86 % en test**.

Estos resultados muestran una mejora global moderada, pero también limitaciones importantes ante cambios bruscos del mercado.

En particular, Ridge presenta dificultades para predecir precios negativos y valores cercanos a cero, por lo que sus resultados todavía deben interpretarse como estimaciones experimentales.

### Análisis de errores

Se estudiaron los errores según:

- Rangos de precio real.
- Horas del día.
- Meses del año.
- Predicciones individuales con mayores desviaciones.
- Diferencias entre entrenamiento y validación.

Los resultados están disponibles en `ml-service/reports/`, junto con las gráficas comparativas y los informes CSV.

## Estructura del repositorio

```text
TFM/
├── data/
│   ├── raw/                       # Datos originales, excluidos de Git
│   ├── unified/                   # Históricos unificados, excluidos de Git
│   ├── processed/
│   │   ├── silver/                # Datos validados
│   │   └── gold/                  # Datasets para ML
│   └── sample/                    # Muestras pequeñas
│
├── scripts/
│   ├── descargar_esios.py
│   ├── actualizar_datos.py
│   ├── auditar_datos.py
│   ├── unir_indicadores.py
│   ├── limpiar_datos.py
│   ├── importar_postgres.py
│   ├── mantener_historico.py
│   ├── pipeline.py
│   └── construir_gold.py
│
├── ml-service/
│   ├── notebooks/
│   │   └── 01_eda.ipynb
│   ├── src/
│   │   ├── baseline.py
│   │   ├── entrenar_modelos.py
│   │   └── analizar_errores.py
│   ├── models/                    # Modelos entrenados
│   └── reports/                   # Métricas y gráficas
│
├── docs/
│   └── entregas/
│       ├── 02/
│       │   ├── 02_datos_y_preparacion.md
│       │   ├── informe_entrega02.json
│       │   └── preparar_entrega02.py
│       └── 03/
│           ├── 03_machine_learning.md
│           ├── informe_entrega03.json
│           └── preparar_entrega03.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

Los directorios de datos voluminosos y los modelos binarios se mantienen localmente y no se incluyen en GitHub.

## Reproducción del experimento de Machine Learning

### 1. Preparación del entorno

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Configuración de PostgreSQL

El proyecto requiere una base de datos PostgreSQL con las mediciones históricas de e·sios importadas.

Las credenciales se configuran mediante variables de entorno `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` y `PGPASSWORD`.

El token de e·sios se configura mediante `ESIOS_TOKEN` cuando sea necesario descargar información.

Por motivos de seguridad, el archivo `.env` no se incluye en el repositorio.

### 3. Construcción del Gold

```powershell
python -u scripts/construir_gold.py
```

Genera:

- `data/processed/gold/dataset_gold_ml.csv`.
- `data/processed/gold/informe_gold_ml.json`.

### 4. Ejecutar el baseline

```powershell
python -u ml-service/src/baseline.py
```

### 5. Entrenar y comparar modelos

```powershell
python -u ml-service/src/entrenar_modelos.py
```

Entrena siete alternativas de Machine Learning, las compara con el baseline y selecciona la mejor según su MAE de validación.

### 6. Analizar los errores

```powershell
python -u ml-service/src/analizar_errores.py
```

Genera tablas y gráficas para estudiar el rendimiento del modelo seleccionado.

### 7. Preparar el informe de la Entrega 03

```powershell
python -u docs/entregas/03/preparar_entrega03.py
```

Genera `docs/entregas/03/informe_entrega03.json` a partir de las métricas obtenidas.

**Nota sobre reproducibilidad:** para ejecutar el experimento completo es necesario disponer de los datos históricos en PostgreSQL. El repositorio conserva el código, los informes y los resultados principales, pero excluye los datos voluminosos.

## Limitaciones actuales

- El modelo utiliza variables temporales y precios históricos, sin incorporar todavía previsiones meteorológicas o energéticas.
- Las mejoras respecto al baseline son moderadas.
- El modelo presenta dificultades ante precios negativos y cambios bruscos.
- La disponibilidad real de los datos en el instante de emisión deberá verificarse antes del uso operativo.
- El experimento utiliza días UTC de 24 horas. Una futura versión adaptada al calendario peninsular deberá contemplar los cambios horarios.

## Próximas fases

1. Verificar la disponibilidad temporal de los predictores y ampliar el dataset Gold.
2. Desarrollar un servicio de predicción mediante FastAPI.
3. Registrar modelos y experimentos con MLflow.
4. Implementar un backend Node.js y una interfaz React.
5. Integrar visualizaciones, predicciones y funcionalidades inteligentes.
6. Preparar Docker y evaluar opciones de despliegue.

## Fuente de datos y uso responsable

Los datos proceden de **e·sios / Red Eléctrica**:

- [API e·sios](https://api.esios.ree.es/)
- [Aviso legal y política de privacidad](https://www.esios.ree.es/es/aviso-legal-y-politica-de-privacidad)

No se publican credenciales, tokens ni históricos completos innecesarios.

Los resultados predictivos constituyen estimaciones estadísticas y no deben interpretarse como garantías de precios futuros.

---

**GridMind AI — Proyecto Final de Máster | Data Engineering, Machine Learning y desarrollo de producto inteligente.**