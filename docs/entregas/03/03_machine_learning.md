# Entrega 03 — Machine Learning

**Proyecto:** GridMind AI  
**Ámbito:** Predicción del precio eléctrico español  
**Tipo de problema:** Regresión supervisada sobre series temporales  
**Fuente de datos:** e·sios / Red Eléctrica  
**Modelo seleccionado:** Ridge Regression

---

## 1. Qué problema resuelve el modelo

GridMind AI tiene como objetivo desarrollar una plataforma inteligente para analizar el mercado eléctrico español y ofrecer estimaciones de sus precios futuros.

El problema abordado en esta entrega consiste en **predecir el precio horario del mercado SPOT español**, expresado en euros por megavatio hora (€/MWh).

El precio de la electricidad presenta una elevada variabilidad, patrones diarios y semanales, cambios estacionales y episodios extremos. Estas características dificultan su estimación mediante reglas fijas.

El modelo de Machine Learning pretende aprender relaciones entre los precios históricos y las variables temporales para generar una estimación del precio en cada hora del siguiente día.

### Funcionalidad y usuarios

La funcionalidad está orientada a usuarios que desean consultar tendencias del mercado eléctrico y conocer qué horas podrían presentar precios más bajos o elevados.

Entre sus posibles aplicaciones se encuentran:

- Visualizar una estimación horaria de precios.
- Comparar las horas previstas dentro de un día.
- Identificar periodos potencialmente económicos.
- Consultar tendencias históricas y posibles cambios de precio.

El resultado puede servir como apoyo informativo para planificar actividades con consumo eléctrico flexible.

**El modelo no ejecuta compras de energía ni automatiza decisiones económicas.** Sus resultados son estimaciones sujetas a incertidumbre.

### Tipo de problema

Se ha elegido un enfoque de **regresión supervisada**, ya que la salida esperada es un valor numérico continuo: el precio de la electricidad en €/MWh.

El horizonte experimental corresponde a **24 horas del siguiente día UTC**.

El objetivo de la Entrega 03 es construir, comparar y evaluar una primera solución predictiva, determinando si mejora una referencia sencilla y si resulta suficientemente útil para el MVP.

---

## 2. Datos de entrada y salida

### 2.1. Origen de los datos

El experimento utiliza el dataset Gold construido a partir del histórico de mediciones de e·sios almacenadas en PostgreSQL.

El proceso de adquisición, actualización, auditoría y preparación inicial de los datos está documentado en la [Entrega 02](../02/02_datos_y_preparacion.md).

Para esta entrega se desarrolló una evolución del Gold inicial, orientada específicamente al entrenamiento de modelos de Machine Learning.

El script encargado de su generación es:

`../../../scripts/construir_gold.py`

### 2.2. Dataset Gold

La serie utilizada corresponde al indicador **600 (precio del mercado SPOT)** y al identificador geográfico **3 (España)**.

| Característica | Valor |
|---|---:|
| Mediciones originales de precio | 137.735 |
| Horas homogeneizadas | 88.127 |
| Registros finales del Gold ML | 87.768 |
| Días completos | 3.657 |
| Variables predictoras utilizadas | 18 |
| Resolución temporal | Horaria |
| Periodo aproximado | Noviembre de 2016 – noviembre de 2026 |
| Variable objetivo | `precio_spot` |
| Unidad | €/MWh |

Se eliminaron 336 observaciones iniciales por no disponer del histórico necesario para calcular los retardos y 23 observaciones finales correspondientes a un día incompleto.

El Gold final no contiene valores nulos ni fechas objetivo duplicadas.

El archivo generado localmente es:

`data/processed/gold/dataset_gold_ml.csv`

### 2.3. Variables de entrada

El modelo utiliza 18 características organizadas en tres grupos.

**Variables de calendario:**

- `hora`
- `dia_semana`
- `mes`
- `fin_semana`

**Variables temporales cíclicas:**

- `hora_sin`
- `hora_cos`
- `semana_sin`
- `semana_cos`
- `mes_sin`
- `mes_cos`

Estas variables permiten representar patrones horarios, semanales y anuales, incluyendo la naturaleza cíclica del calendario.

**Variables basadas en precios históricos:**

- `precio_lag_48h`
- `precio_lag_72h`
- `precio_lag_168h`
- `precio_lag_336h`
- `precio_media_24h`
- `precio_std_24h`
- `precio_media_168h`
- `precio_std_168h`

Los retardos y las estadísticas móviles permiten incorporar información sobre el comportamiento anterior del precio.

Las estadísticas móviles se calculan sobre series desplazadas 48 horas, de forma que no incorporan precios del propio día objetivo.

### 2.4. Variable objetivo y salida

La variable objetivo es:

`precio_spot`

Representa el precio horario real del mercado eléctrico español, expresado en €/MWh.

Cada fila del Gold corresponde a una hora objetivo y contiene las características utilizadas para estimar su precio.

La salida del modelo es un único valor numérico para esa hora.

Agrupando 24 predicciones consecutivas se obtiene una curva de precios prevista para el siguiente día UTC.

### 2.5. Riesgos de calidad y data leakage

El principal riesgo metodológico es utilizar información que todavía no estaría disponible cuando se emitiera una predicción real.

Para reducir este riesgo se aplicaron las siguientes medidas:

- Los conjuntos de entrenamiento, validación y prueba se separaron cronológicamente.
- Se utilizaron variables de calendario y retardos históricos.
- No se incluyeron precios correspondientes a la hora objetivo como variables predictoras.
- Se descartaron los periodos iniciales sin histórico suficiente.
- No se utilizaron variables de demanda real futura ni de generación real futura.

El experimento simula la emisión de predicciones a las **00:00 UTC del día anterior al día objetivo**.

**Limitación importante:** la disponibilidad real de los precios publicados en ese instante todavía debe verificarse. Asimismo, para una simulación operativa estricta deberá garantizarse que el entrenamiento del modelo solo utiliza etiquetas ya conocidas en cada fecha de emisión.

Por tanto, los resultados actuales representan una **evaluación histórica experimental**, no una validación completa de un servicio productivo en tiempo real.

El sistema también deberá adaptar el tratamiento de días UTC al horario `Europe/Madrid`, considerando los cambios estacionales de hora.

---

## 3. Baseline y selección de modelos

### 3.1. Baseline

Para establecer una referencia sencilla se evaluaron tres estrategias:

| Baseline | Descripción |
|---|---|
| Retardo de 48 horas | Utiliza el precio de hace dos días |
| Retardo de 168 horas | Utiliza el precio de la misma hora de hace una semana |
| Combinado | Calcula la media de ambos precios históricos |

La estrategia combinada obtuvo el menor MAE en validación y se seleccionó como baseline principal.

Sus resultados fueron:

| Modelo | MAE validación | RMSE validación | R² validación |
|---|---:|---:|---:|
| Baseline 48h | 28,2097 | 39,6893 | 0,3871 |
| Baseline 168h | 30,6895 | 43,3081 | 0,2703 |
| **Baseline combinado** | **25,5716** | **34,6513** | **0,5328** |

Este baseline no requiere entrenamiento y permite comprobar si un algoritmo de Machine Learning aporta una mejora frente a una regla histórica sencilla.

### 3.2. Modelos de Machine Learning

Se entrenaron siete alternativas:

1. Ridge Regression.
2. Random Forest con profundidad máxima 8.
3. Random Forest con profundidad máxima 16.
4. XGBoost con profundidad máxima 3.
5. XGBoost con profundidad máxima 5.
6. XGBoost con profundidad máxima 7.
7. LightGBM.

Se escogieron estos enfoques por su capacidad para establecer una comparación entre un modelo lineal regularizado y varios algoritmos basados en árboles.

Ridge ofrece una alternativa sencilla, rápida e interpretable. Random Forest, XGBoost y LightGBM permiten capturar relaciones no lineales, aunque pueden presentar mayor riesgo de sobreajuste.

Todos los modelos utilizaron las mismas 18 variables predictoras y los mismos conjuntos temporales.

### 3.3. Comparación de resultados

La selección se realizó utilizando el **menor MAE en validación**, sin emplear el conjunto de test para elegir el modelo.

| Modelo | MAE Train | MAE Val | Diferencia MAE | RMSE Val | R² Val |
|---|---:|---:|---:|---:|---:|
| **Ridge** | **14,2134** | **24,1583** | **9,9450** | **32,0502** | **0,6004** |
| XGBoost profundidad 3 | 12,0024 | 24,7384 | 12,7359 | 32,4653 | 0,5899 |
| Baseline combinado | 14,7054 | 25,5716 | 10,8662 | 34,6513 | 0,5328 |
| Random Forest profundidad 8 | 11,6692 | 25,6915 | 14,0223 | 33,7008 | 0,5581 |
| Random Forest profundidad 16 | 6,0446 | 25,7247 | 19,6801 | 33,8194 | 0,5550 |
| XGBoost profundidad 5 | 9,5012 | 25,8152 | 16,3140 | 33,5878 | 0,5611 |
| LightGBM | 8,4774 | 26,2094 | 17,7320 | 34,0787 | 0,5482 |
| XGBoost profundidad 7 | 6,6504 | 26,5005 | 19,8500 | 34,4185 | 0,5391 |

**Ridge fue el modelo seleccionado**, al conseguir un MAE de validación de **24,1583 €/MWh**, frente a los **25,5716 €/MWh** del baseline.

La mejora relativa fue del **5,53 %**.

Los modelos de árboles más profundos consiguieron errores mucho menores durante el entrenamiento, pero no mejoraron su comportamiento en validación. Esto constituye una señal de posible sobreajuste, aunque también puede influir el cambio de condiciones del mercado entre periodos.

La comparación completa puede consultarse en:

`../../../ml-service/reports/comparacion_modelos_validacion.csv`

![Comparación de MAE entre modelos](../../../ml-service/reports/comparacion_mae_modelos.png)

![Comparación entre entrenamiento y validación](../../../ml-service/reports/overfitting_modelos.png)

---

## 4. Validación y evaluación

### 4.1. Estrategia temporal

La división de los datos se realizó respetando su orden cronológico.

| Conjunto | Observaciones | Periodo |
|---|---:|---|
| Train | 70.248 | 15/11/2016 – 19/11/2024 |
| Validation | 8.760 | 20/11/2024 – 19/11/2025 |
| Test | 8.760 | 20/11/2025 – 19/11/2026 |

El conjunto de entrenamiento se utilizó para ajustar los modelos.

El conjunto de validación se utilizó para comparar alternativas y seleccionar Ridge.

El conjunto de test se reservó para evaluar el modelo seleccionado sobre un periodo posterior.

Esta separación evita mezclar aleatoriamente observaciones pasadas y futuras, aunque no sustituye las comprobaciones adicionales de disponibilidad temporal necesarias para una simulación operativa.

### 4.2. Métricas seleccionadas

Se utilizaron las siguientes métricas:

**MAE (Mean Absolute Error):** error absoluto medio en €/MWh. Es la métrica principal para seleccionar el modelo.

**RMSE (Root Mean Squared Error):** penaliza especialmente las predicciones con errores elevados.

**R² (coeficiente de determinación):** compara la calidad de las predicciones con una referencia basada en la media del conjunto evaluado.

**MedAE (Median Absolute Error):** mediana del error absoluto, menos sensible que el MAE a los valores extremos.

**Bias (sesgo medio):** diferencia media entre la predicción y el valor real. Un valor positivo indica tendencia a sobreestimar.

**Diferencia MAE Train/Validation:** permite identificar discrepancias entre el rendimiento en entrenamiento y validación, que pueden sugerir sobreajuste o cambios entre periodos.

### 4.3. Resultados finales en test

Tras seleccionar Ridge mediante validación, se realizó su evaluación sobre las 8.760 observaciones de test.

| Métrica | Baseline combinado | Ridge |
|---|---:|---:|
| MAE (€/MWh) | 25,4063 | **24,9343** |
| RMSE (€/MWh) | 36,2224 | **34,1450** |
| R² | 0,7583 | **0,7853** |
| MedAE (€/MWh) | 18,2106 | **18,1739** |
| Bias (€/MWh) | **−0,3342** | +1,8183 |

Ridge obtuvo una mejora del **1,86 % en MAE** respecto al baseline en test.

También redujo el RMSE y aumentó el R². Sin embargo, la mejora de MedAE fue mínima y el baseline presentó un sesgo medio más cercano a cero.

Estos resultados indican que Ridge ofrece una mejora global, pero de magnitud moderada.

### 4.4. Análisis de errores y limitaciones

El análisis de errores permitió identificar situaciones en las que el modelo presenta dificultades.

**Errores según el nivel del precio**

| Rango de precio real (€/MWh) | Observaciones | MAE Ridge | MAE Baseline |
|---|---:|---:|---:|
| Negativo | 765 | 14,41 | **8,07** |
| De 0 a 50 | 2.459 | 29,08 | **27,02** |
| De 50 a 100 | 2.215 | **22,13** | 26,12 |
| De 100 a 150 | 1.371 | **25,63** | 28,17 |
| 150 o más | 1.950 | **26,52** | 27,41 |

Ridge obtuvo mejores resultados en los rangos de precio de 50 €/MWh en adelante.

Sin embargo, presentó un rendimiento inferior al baseline en precios negativos y en el rango de 0 a 50 €/MWh.

La mayor diferencia se observó en los precios negativos, donde Ridge registró un MAE de **14,41 €/MWh** frente a los **8,07 €/MWh** del baseline.

Este resultado constituye una limitación importante para un producto orientado a identificar horas especialmente económicas.

![Errores por rango de precio](../../../ml-service/reports/errores_por_rango_precio.png)

**Errores según la hora y el mes**

El análisis temporal mostró que octubre y noviembre presentaron los mayores errores medios de Ridge, con **42,19 €/MWh** y **39,65 €/MWh**, respectivamente.

Las mayores dificultades horarias se concentraron alrededor de las 09:00–10:00, con tendencia a sobreestimar los precios durante parte de las horas centrales del día.

En determinadas horas de la tarde-noche, Ridge presentó mejores resultados que el baseline.

![Errores por hora](../../../ml-service/reports/errores_por_hora.png)

![Errores por mes](../../../ml-service/reports/errores_por_mes.png)

**Errores extremos**

Las mayores desviaciones individuales superaron los 150 €/MWh.

Por ejemplo, el 18 de octubre de 2026 a las 08:00 UTC se registró:

- Precio real: **3,39 €/MWh**.
- Predicción Ridge: **159,10 €/MWh**.
- Error absoluto: **155,71 €/MWh**.

Este caso evidencia las dificultades del modelo para anticipar cambios bruscos de precio utilizando únicamente el calendario y los valores históricos.

![Precio real frente a predicho](../../../ml-service/reports/precio_real_vs_predicho.png)

![Dispersión de precios reales y predichos](../../../ml-service/reports/dispersion_real_vs_predicho.png)

### 4.5. Interpretación global

La evaluación muestra que Ridge mejora al baseline en las métricas principales, pero todavía presenta errores relevantes.

Las principales limitaciones identificadas son:

- Mejora relativamente pequeña del MAE en test.
- Dificultades con precios negativos y cercanos a cero.
- Errores elevados en episodios de volatilidad.
- Ausencia de previsiones energéticas y meteorológicas como variables predictoras.
- Necesidad de comprobar la disponibilidad real de las entradas en el instante de emisión.
- Necesidad de adaptar el horizonte UTC al calendario operativo español.

Por tanto, los resultados permiten seleccionar una primera solución técnica, pero no justifican todavía un uso operativo sin advertencias.

---

## 5. Decisión y uso en el producto

### 5.1. Solución seleccionada

Se selecciona **Ridge Regression** como primera solución de Machine Learning para GridMind AI.

La decisión se fundamenta en:

1. Obtiene el menor MAE de validación de los modelos comparados.
2. Mejora el baseline tanto en validación como en test.
3. Presenta menor complejidad que las alternativas basadas en conjuntos de árboles.
4. Tiene un tiempo de entrenamiento muy reducido.
5. Permite construir un primer servicio de predicción sencillo y reproducible.

El modelo se ha guardado localmente en:

`ml-service/models/modelo_final.joblib`

### 5.2. Valor para el MVP

El resultado de Ridge puede servir para desarrollar una primera funcionalidad experimental de consulta de precios previstos.

Para cada hora objetivo, el servicio devolvería:

- Fecha y hora de la predicción.
- Precio eléctrico estimado en €/MWh.
- Identificador del modelo utilizado.
- Fecha de emisión de la predicción.

El frontend podría utilizar las 24 estimaciones para mostrar una curva horaria e identificar las horas con precios previstos más altos o más bajos.

El usuario debe poder distinguir claramente entre **precios históricos reales** y **precios futuros estimados**.

### 5.3. Formato previsto de salida

El siguiente ejemplo es ilustrativo y no representa una predicción generada por el modelo.

```json
{
  "modelo": "Ridge",
  "unidad": "EUR/MWh",
  "zona_horaria": "UTC",
  "fecha_emision_utc": "2026-11-20T00:00:00Z",
  "predicciones": [
    {
      "fecha_objetivo_utc": "2026-11-21T00:00:00Z",
      "precio_estimado": 72.45
    },
    {
      "fecha_objetivo_utc": "2026-11-21T01:00:00Z",
      "precio_estimado": 68.10
    }
  ],
  "advertencia": "Predicciones experimentales sujetas a incertidumbre."
}
```

En una integración real, la respuesta incluiría todas las horas del horizonte previsto.

### 5.4. ¿Es suficiente para el MVP?

**Ridge es suficiente como base técnica para un MVP experimental de visualización de predicciones**, porque permite generar estimaciones numéricas y ha demostrado una mejora frente a una referencia sencilla.

Sin embargo, **no se considera todavía suficiente para ofrecer recomendaciones económicas automatizadas o garantizar las horas más baratas**, especialmente debido a sus errores en precios negativos y a la disponibilidad temporal pendiente de validar.

Antes de utilizarlo como servicio operativo, será necesario comprobar los horarios de publicación de los datos, reproducir la generación de características en inferencia y validar el rendimiento mediante una simulación temporal estricta.

### 5.5. Próximas mejoras

Como continuidad del proyecto se plantea:

- Incorporar previsiones de demanda eléctrica, generación solar y generación eólica, verificando su disponibilidad antes de la predicción.
- Evaluar modelos con variables energéticas adicionales.
- Aplicar validación temporal con múltiples ventanas de entrenamiento.
- Analizar la incertidumbre de las estimaciones.
- Desarrollar un servicio de inferencia mediante FastAPI.
- Registrar experimentos y versiones de modelos con MLflow.
- Integrar los resultados en el frontend de GridMind AI.

---

## 6. Reproducibilidad y evidencias

El código utilizado está organizado en el directorio `ml-service/src/`.

| Archivo | Función |
|---|---|
| `scripts/construir_gold.py` | Generar el dataset Gold desde PostgreSQL |
| `ml-service/src/baseline.py` | Calcular referencias históricas |
| `ml-service/src/entrenar_modelos.py` | Entrenar y comparar modelos |
| `ml-service/src/analizar_errores.py` | Analizar los errores del modelo seleccionado |
| `ml-service/notebooks/01_eda.ipynb` | Documentar el análisis exploratorio |
| `docs/entregas/03/preparar_entrega03.py` | Preparar el informe de la entrega |

### Orden de ejecución

Los siguientes comandos se ejecutan desde la raíz del repositorio, con las dependencias instaladas y PostgreSQL configurado:

```powershell
python -u scripts/construir_gold.py
python -u ml-service/src/baseline.py
python -u ml-service/src/entrenar_modelos.py
python -u ml-service/src/analizar_errores.py
python -u docs/entregas/03/preparar_entrega03.py
```

### Principales resultados guardados

- `ml-service/reports/comparacion_modelos_validacion.csv`
- `ml-service/reports/comparacion_final_test.csv`
- `ml-service/reports/experimento_ml.json`
- `ml-service/reports/predicciones_modelo_final_test.csv`
- `ml-service/reports/analisis_errores_por_rango.csv`
- `ml-service/reports/analisis_errores_por_hora.csv`
- `ml-service/reports/analisis_errores_por_mes.csv`
- `docs/entregas/03/informe_entrega03.json`

El repositorio publica el código y las evidencias principales, pero excluye los datos históricos voluminosos, las credenciales y el entorno virtual.

Para reproducir el experimento completo se requiere disponer de la base PostgreSQL con el histórico correspondiente.

---

## Conclusión general

La Entrega 03 ha permitido desarrollar y evaluar una primera solución de Machine Learning para la predicción horaria del precio eléctrico español.

A partir de un dataset Gold de **87.768 observaciones**, se construyó un baseline estacional y se compararon siete alternativas de Machine Learning utilizando separación cronológica.

**Ridge Regression resultó seleccionado**, con un MAE de validación de **24,16 €/MWh** y un MAE de test de **24,93 €/MWh**.

Aunque la mejora respecto al baseline en test fue moderada (**1,86 %**), el experimento permitió identificar una solución reproducible y analizar sus principales limitaciones, especialmente durante periodos de precios negativos y cambios bruscos.

Los resultados constituyen una base para el desarrollo del MVP experimental de GridMind AI y permiten definir una hoja de ruta para mejorar la capacidad predictiva e integrar las estimaciones en el producto.

**El valor principal de esta entrega es demostrar, mediante resultados medibles y reproducibles, qué aporta el Machine Learning, dónde presenta limitaciones y cómo podrían utilizarse sus predicciones de forma responsable.**