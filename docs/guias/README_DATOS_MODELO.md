# Ingeniería de datos, modelo Ridge y evaluación

## 1. Fuente y almacenamiento

La fuente principal es la API de **e·sios / Red Eléctrica**. Los scripts de `scripts/` descargan, auditan, limpian y transforman datos. La base **PostgreSQL `gridmind_ai`** contiene la tabla `public.mediciones` con medidas por indicador (`indicator_id`), ámbito (`geo_id`), instante (`fecha_utc`) y valor (`valor`). Existe además `public.indicadores` con campos como `nombre`, `descripcion`, `unidad` y `frecuencia`.

Las capas `raw`, `silver`, `gold`, `metadata`, `archive` y `reports` sirven para separar entrada, tratamiento y evidencias. No todas las capas contienen datos versionados en Git: los históricos masivos se excluyen deliberadamente.

## 2. Scripts principales

| Script | Finalidad |
|---|---|
| `descargar_esios.py`, `actualizar_datos.py` | Consulta de la fuente y actualización incremental |
| `auditar_datos.py` | Controles y reportes de calidad |
| `limpiar_datos.py`, `unir_indicadores.py`, `construir_gold.py` | Transformación y consolidación |
| `importar_postgres.py` | Carga de datos procesados a PostgreSQL |
| `mantener_historico.py` | Mantenimiento del almacenamiento |
| `pipeline.py` | Orquestación de actualización, validación, carga y predicción |
| `inspeccionar_metadatos.py` | Inspección SQL solo-lectura |
| `consultar_metadatos_generacion.py` | Descarga puntual de nombres de zonas y magnitudes |
| `consultar_valor_generacion.py` | Contraste de medición local con e·sios |

Los scripts auxiliares de evaluación (`buscar_dias_demo.py`, `evaluar_dias_demo.py`) se conservan como herramientas de análisis, no como ejecución diaria obligatoria.

## 3. Indicadores usados en la aplicación

- **600, precio SPOT:** comparación de España, Portugal, Francia, Alemania, Bélgica y Países Bajos, en **€/MWh**.
- **10037, generación eólica medida:** desglose territorial con nombres de provincia.
- **10043, generación medida total:** desglose territorial con nombres de provincia.
- Otros indicadores de demanda, generación prevista/programada y consumo forman parte del catálogo de exploración y análisis. Cada indicador requiere una interpretación propia; no sumar indiscriminadamente series de distinta naturaleza.

El archivo pequeño `data/processed/reports/metadatos_generacion.json` se conserva en Git porque permite resolver `geo_id` a nombres oficiales en la API. Algunos territorios tienen fechas históricas de actualización distintas y sus series no son datos en tiempo real.

## 4. Integridad y trazabilidad

Se verificó en el desarrollo el indicador **10037**, Geo **22 (Almería)**, a **2026-10-31 22:00 UTC**:

| Procedencia | Valor numérico |
|---|---:|
| PostgreSQL | 23.007 |
| API e·sios | 23.007 |
| Diferencia | 0 |

La coincidencia valida esa medición concreta y su persistencia, **no** confirma por sí sola la unidad física. Los metadatos oficiales consultados identifican la magnitud como «Energía» y no proporcionaron un campo de unidad explícito. La aplicación evita etiquetar sin respaldo esas series como MWh.

## 5. Modelo predictivo

La tarea principal es generar **24 estimaciones de precio SPOT** para un día objetivo. Se utiliza un **Ridge V1** publicado en `ml-service/models/modelo_final.joblib`. Las variables incorporan información calendario/periódica y retardos/estadísticos de precios previos, evitando introducir observaciones posteriores al instante de corte.

Durante el desarrollo se compararon Ridge, XGBoost, LightGBM y un baseline mediante validación cronológica. En el bloque de evaluación de **1.200 horas, del 1 de octubre al 19 de noviembre de 2026**, se obtuvieron estos MAE aproximados (€/MWh):

| Modelo | MAE |
|---|---:|
| Ridge V1 (publicado) | 44,998 |
| Baseline | 46,373 |
| XGBoost V2 | 47,31 |
| LightGBM V2 | 48,48 |
| Ridge V2 | 45,163 |

El modelo publicado fue seleccionado por sus resultados en esa evaluación; no se propone reentrenarlo automáticamente cada noche. Las cifras dependen del periodo evaluado y no deben extrapolarse a otros meses sin nueva comprobación.

## 6. Predicción y evaluación

`ml-service/src/predecir.py` genera o reutiliza un archivo inmutable `ml-service/predictions/diario/prediccion_YYYY-MM-DD.json`; puede generar también CSV. El seguimiento (`/predicciones/seguimiento`) alinea las 24 horas UTC pronosticadas con los precios reales disponibles, calculando indicadores como MAE y RMSE.

Existen ejemplos de evaluación histórica en `ml-service/reports/demo/` y reportes semanales en `ml-service/reports/semanal/`. Estos informes se pueden versionar si no incorporan datos sensibles y mantienen un tamaño razonable.

La política de limpieza de predicciones trata JSON y CSV del mismo día como una predicción y conserva una ventana de archivos recientes, sin borrar los ejemplos académicos de `reports/demo`.

## 7. Limitaciones metodológicas

- Las series de generación no deben interpretarse automáticamente en MWh ni agregarse como energía acumulada sin verificar escala e intervalo.
- Una correlación o una buena métrica retrospectiva no demuestra causalidad ni garantiza la precisión futura.
- La comparación territorial solo usa **horas comunes**; esto puede reducir el número de puntos de la ventana solicitada.
- Una predicción emitida después de la fecha planificada no debe atribuirse falsamente a una emisión anterior.
- El repositorio excluye históricos voluminosos: la reproducción completa requiere aprovisionar datos externos.

[Documentación](../README.md) · [README principal](../../README.md)
