# GridMind AI — Incidencias, decisiones técnicas y lecciones aprendidas

> **Trabajo de Fin de Máster · Registro técnico de desarrollo · Diciembre de 2026**
>
> Este documento recoge problemas encontrados durante la construcción de GridMind AI, decisiones adoptadas, pruebas observadas y cuestiones aún abiertas. Es un registro de ingeniería y no pretende presentar como validadas funcionalidades que todavía no se han probado de extremo a extremo.

## 1. Propósito y alcance

GridMind AI integra ingesta de datos de e·sios, procesamiento y almacenamiento en PostgreSQL, análisis energético con React/FastAPI y predicción horaria del precio SPOT español mediante un modelo Ridge. Además, incorpora un pipeline operativo, seguimiento de predicciones, contenedores Docker y configuración de integración continua.

El objetivo de este registro es dejar constancia de **qué problema se detectó, qué evidencia permitió diagnosticarlo, qué solución se aplicó y cómo se verificó**. Separar hechos comprobados de tareas pendientes facilita tanto la reproducibilidad como la defensa del TFM.

**Convenciones de estado:**

- **Verificado:** existe una ejecución, salida o respuesta observada que confirma el resultado descrito.
- **Implementado / pendiente de prueba completa:** existe código o configuración, pero no consta una validación integral.
- **Pendiente:** todavía falta evidencia o una decisión definitiva.

## 2. Resumen de incidencias

| ID | Área | Incidencia o riesgo | Resolución o decisión | Estado |
|---|---|---|---|---|
| INC-01 | Modelado | Rendimiento variable entre algoritmos y días | Evaluación temporal y conservación de Ridge V1 | Verificado en las comparaciones realizadas |
| INC-02 | Predicciones | Riesgo de sobrescribir pronósticos ya emitidos | Reutilizar archivos diarios existentes | Verificado en la rama con archivo existente |
| INC-03 | Pipeline | Riesgo de duplicar registros y salidas | Centralización en `predictions/diario` y limpieza controlada | Implementado; revisar flujos históricos |
| INC-04 | Geografía | Códigos `Geo ID` sin nombres comprensibles | Consulta de metadatos oficiales de e·sios | Verificado en la API |
| INC-05 | Generación | Unidad física ausente en la base de datos | Evitar etiquetar valores como MWh sin prueba documental | Pendiente de confirmación de unidad |
| INC-06 | Fuente externa | Respuestas lentas y `ReadTimeout` de e·sios | Metadatos locales y consultas puntuales | Verificado como recuperación puntual |
| INC-07 | Frontend | Paneles juntos, filtro territorial excesivo | CSS compacto y separación de paneles | Implementado; revisión visual realizada |
| INC-08 | Frontend/API | Campos y rutas territoriales inconsistentes | Alinear el cliente con `/geografia/generacion/zonas` | Verificado en respuestas de API |
| INC-09 | Frontend | Nombres SPOT mostrados como zonas sin identificar | Correspondencia de países del indicador 600 | Implementado; comprobar todos los filtros |
| INC-10 | Docker | Imagen API sin dependencias compatibles con el código | Uso de `psycopg2-binary` | Verificado con conexión real |
| INC-11 | Docker | Diferencia entre `localhost` de Windows y del contenedor | `host.docker.internal` para PostgreSQL local | Verificado con `SELECT COUNT(*)` |
| INC-12 | Docker/frontend | URL de API fija en el navegador | Configuración Vite y proxy Nginx en el mismo origen | Verificado mediante rutas HTTP a través de Nginx |
| INC-13 | Repositorio | Exclusión del modelo y metadatos necesarios | Excepciones específicas en `.gitignore` | Verificado en `git status` |
| INC-14 | Calidad | Carpeta de tests inicialmente vacía | Crear pruebas unitarias y configurar GitHub Actions | Pendiente de confirmar ejecución de pytest y CI |
| INC-15 | Automatización | Programación diaria dependiente de Windows encendido | Scripts de tarea programada entregados como propuesta | Preparado, no activado |

## 3. Selección del modelo y dificultades de predicción

### INC-01 — Comparación de Ridge, XGBoost, LightGBM y baseline

**Situación.** El problema de pronosticar precios SPOT presenta cambios bruscos, días atípicos y comportamientos temporales heterogéneos. Una mayor complejidad algorítmica no garantizó mejores resultados.

**Diagnóstico.** Se realizaron comparaciones cronológicas, evitando aleatorizar las observaciones temporales. En la evaluación de aproximadamente 1.200 horas del periodo de prueba de octubre-noviembre de 2026 se registraron estos MAE aproximados:

| Alternativa | MAE (€/MWh) |
|---|---:|
| Ridge V1 | 44,998 |
| Baseline | 46,373 |
| Ridge V2 | 45,163 |
| XGBoost V2 | 47,31 |
| LightGBM V2 | 48,48 |

**Decisión.** Mantener **Ridge V1** como modelo publicado por su comportamiento comparativo, sencillez y facilidad de mantenimiento. El artefacto se guarda en `ml-service/models/modelo_final.joblib`.

**Limitación.** La diferencia frente al baseline es moderada y los errores de ciertos días siguen siendo elevados. No se debe presentar el sistema como un predictor infalible ni extrapolar el resultado de ese periodo a cualquier condición de mercado.

**Evidencia recomendada.** Conservar en `docs/` o `ml-service/reports/` la tabla de resultados, la fecha de corte temporal, el método de evaluación, las versiones de las dependencias y las métricas por tramo.

### INC-02 — Conservación del pronóstico original

**Situación.** Un sistema de seguimiento pierde trazabilidad si puede regenerar una predicción histórica usando datos obtenidos después de la fecha de emisión y sustituir el resultado anterior.

**Solución.** La función de predicción y el pipeline priorizan el archivo diario previamente almacenado y conservan la versión original cuando existe.

**Evidencia observada.** Una ejecución controlada del pipeline el 3 de diciembre de 2026 indicó que `prediccion_2026-12-04.json` ya existía y que se conservaba sin sobrescribirlo.

**Pendiente.** Demostrar también el recorrido de generación de una predicción nueva cuando el archivo todavía no exista, preferiblemente en un entorno de prueba o con una fecha controlada; no confundir esta comprobación con el caso de reutilización ya validado.

### INC-03 — Salidas duplicadas y política de limpieza

**Situación.** Se habían empleado ubicaciones distintas para predicciones diarias, con riesgo de duplicación entre `predictions/diario` y `predictions/registro/diario`.

**Decisión.** Utilizar `ml-service/predictions/diario/` como ubicación de referencia, conservar las demostraciones históricas en `ml-service/reports/demo/` y aplicar una política de retención sobre los resultados temporales.

**Evidencia observada.** La ejecución controlada del pipeline informó de siete predicciones diarias y tres semanales disponibles, sin archivos eliminados en esa ocasión. Ese resultado no implica que la política haya sido probada en todos los escenarios de eliminación.

**Precaución.** No eliminar carpetas históricas de forma indiscriminada: contrastar el contenido antes de suprimir posibles duplicados.

## 4. Ingesta, trazabilidad y semántica de datos

### INC-04 — Identificadores geográficos sin nombre

**Situación.** En el frontend aparecían `Geo 22`, `Geo 23`, etc. La tabla `mediciones` almacena `geo_id`, pero no incluye una descripción geográfica legible.

**Diagnóstico.** Se inspeccionó la base de datos y se consultaron metadatos oficiales de e·sios para los indicadores `10037` (generación eólica medida) y `10043` (generación total medida).

**Solución.** Guardar un catálogo JSON pequeño en `data/processed/reports/metadatos_generacion.json` y usarlo desde `geografia_api.py` al devolver las zonas. Para zonas históricas ausentes en el catálogo específico de un indicador, se recuperaron nombres coincidentes del catálogo del otro indicador, priorizando el solicitado.

**Evidencia.** La respuesta HTTP de `/geografia/generacion/zonas?indicador_id=10037` pasó a incluir nombres como **Almería (22)**, **Cádiz (23)** y **Madrid (31)**.

**Decisión de diseño.** Conservar el identificador de e·sios como información secundaria, evitando inventar nombres cuando no exista correspondencia verificable.

### INC-05 — Magnitud «Energía» frente a unidad exacta

**Situación.** Los metadatos de los indicadores `10037` y `10043` devolvieron la magnitud `Energía`, pero no un campo explícito de unidad. En PostgreSQL, los ejemplos inspeccionados de `public.indicadores.unidad` estaban vacíos.

**Comprobación de integridad.** Para el indicador `10037`, Almería, **31/10/2026 a las 22:00 UTC**, se obtuvo `23.007` tanto de e·sios como de PostgreSQL, con diferencia numérica de `0.000000`.

**Interpretación correcta.** Esta coincidencia prueba la conservación de esa observación, **no** que su unidad sea MWh. Tampoco basta la existencia de registros horarios para inferir la escala física.

**Decisión.** No asignar una unidad no verificada en gráficos, estadísticas o API. Mostrar una explicación breve de la agregación horaria cuando resulte necesaria.

**Pendiente.** Localizar y conservar una referencia inequívoca de la unidad original y comprobar si alguna transformación de la ingesta afecta a esa unidad antes de cerrar esta cuestión.

### INC-06 — Disponibilidad irregular de e·sios

**Situación.** Una segunda consulta de metadatos devolvió `requests.exceptions.ReadTimeout` tras esperar una respuesta durante 30 segundos.

**Solución operativa.** Reutilizar el JSON de metadatos que ya se había guardado correctamente y evitar consultas repetidas que no aportaban información nueva. Para verificaciones puntuales, consultar intervalos y zonas específicos.

**Lección.** Una dependencia externa puede fallar sin que ello signifique que PostgreSQL, el frontend o el modelo estén dañados. Distinguir fallos de red de errores de transformación facilita el diagnóstico.

## 5. Integración de frontend y backend

### INC-07 — Densidad visual excesiva

**Situación.** La página de geografía mostraba paneles con poca separación y un selector territorial demasiado alto.

**Intervención.** Añadir espaciado explícito a los contenedores de secciones y limitar la altura del selector de zonas, conservando el desplazamiento interior y adaptando el diseño a pantallas pequeñas.

**Resultado.** El formulario quedó más compacto y la identificación territorial es más comprensible. Los ajustes se realizaron en `frontend/src/styles/Geografia.css` y `frontend/src/pages/GeneracionTerritorial.jsx`.

### INC-08 — Contrato de API inconsistente para las zonas

**Situación.** Una versión del cliente consultaba una ruta de zonas distinta de la implementada por `geografia_api.py` y esperaba nombres de campos diferentes (`geo_name` frente a `nombre`; `ultima_fecha_utc` frente a `ultima_medicion_utc`).

**Corrección.** Ajustar el cliente al contrato de `/geografia/generacion/zonas?indicador_id=...` y normalizar las propiedades devueltas. Mantener el contrato como referencia para futuras modificaciones.

**Prueba.** La API territorial devolvió los nombres oficiales y posteriormente pudo consultarse a través del proxy Nginx de Docker.

### INC-09 — Países SPOT etiquetados como zonas genéricas

**Situación.** En «Explorar datos», el indicador `600` mostraba nombres como «Zona 3 · nombre pendiente de verificar» a pesar de que los países eran conocidos.

**Decisión.** Incorporar la correspondencia conocida del indicador `600`: Portugal (1), Francia (2), España (3), Alemania (8826), Bélgica (8827) y Países Bajos (8828).

**Alcance.** La correspondencia se aplica específicamente al indicador de precios SPOT; no debe extenderse automáticamente a otros indicadores, pues un mismo código debe interpretarse en su contexto de fuente y catálogo.

## 6. Docker y despliegue reproducible

### INC-10 — Incompatibilidad de controlador de PostgreSQL

**Situación.** `conectar_postgres()` importa `psycopg2`, pero la primera lista de dependencias del contenedor usaba `psycopg[binary]` (psycopg v3).

**Corrección.** Añadir `psycopg2-binary` a `requirements-docker.txt` para que coincida con el código ejecutado. Es importante distinguir los dos controladores, que no son intercambiables por nombre de importación.

**Prueba.** El contenedor terminó conectando a PostgreSQL y ejecutó una consulta SQL de solo lectura.

### INC-11 — Conexión a PostgreSQL del anfitrión

**Situación.** Dentro de un contenedor Linux, `localhost` identifica al propio contenedor, no al Windows donde estaba PostgreSQL.

**Solución.** Configurar `PGHOST=host.docker.internal` en `compose.yaml`, conservar las credenciales fuera de la imagen y utilizar la base existente del anfitrión, sin crear otra instancia ni copiar diez millones de mediciones.

**Prueba observada.** Desde el contenedor se ejecutó `SELECT COUNT(*) FROM public.mediciones`, con resultado **10.669.489 registros**. El endpoint `/dashboard/resumen?dias=1` también devolvió métricas reales a través del backend Docker.

**Limitación.** Este despliegue está probado contra un PostgreSQL ya instalado y cargado en Windows. No debe describirse como un despliegue completamente autónomo con base de datos inicializada automáticamente.

### INC-12 — URL fija de la API y proxy inverso

**Situación.** `frontend/src/utils.js` apuntaba inicialmente a `http://127.0.0.1:8000`, dirección válida para el desarrollo local, pero no adecuada para servir React desde Nginx en el puerto `8080`.

**Solución.** Permitir configurar la URL mediante `VITE_API_URL`; durante la construcción para Docker se utiliza cadena vacía para solicitar rutas relativas. Nginx reenvía `/dashboard/`, `/geografia/`, `/indicadores/`, `/predicciones` y `/sistema/` a FastAPI.

**Pruebas observadas.** Tras `docker compose up --build -d`, ambos contenedores figuraban como activos. Las peticiones a `http://127.0.0.1:8080/dashboard/resumen?dias=1` y a `/geografia/generacion/zonas?indicador_id=10037` devolvieron datos.

**Detalle menor.** En PowerShell algunos acentos se representaron con caracteres incorrectos (`GeneraciÃ³n`), compatible con un problema de codificación de salida de la consola; se debe comprobar aparte cómo se muestra el texto en el navegador antes de diagnosticar un fallo de API.

## 7. Control de versiones, calidad y operación

### INC-13 — Artefactos necesarios ignorados por Git

**Situación.** Las reglas generales de `.gitignore` excluían todos los `.joblib` y la carpeta de reportes, incluyendo el modelo publicado y los nombres oficiales de las provincias.

**Corrección.** Añadir excepciones para:

- `ml-service/models/modelo_final.joblib` (2.522 bytes).
- `data/processed/reports/metadatos_generacion.json` (7.120 bytes).

**Evidencia.** Ambos aparecieron en `git status --short --untracked-files=all`, listos para seguimiento. Permanecen excluidos `.env`, datasets voluminosos y registros temporales.

**Precaución.** Una regla `.gitignore` no elimina credenciales previamente incorporadas al historial. Revisar la preparación del commit y los ficheros rastreados antes de publicar.

### INC-14 — Tests y GitHub Actions

**Situación.** La carpeta `ml-service/tests` estaba vacía. La primera ejecución de `python -m pytest ml-service/tests -q` devolvió **«no tests ran»**.

**Medida.** Preparar `test_gridmind.py` con verificaciones de metadatos, nombres territoriales, artefactos y OpenAPI; configurar `.github/workflows/ci.yml` para comprobación de sintaxis, `pytest`, compilación del frontend y build de Docker.

**Estado.** **No consta en este registro una salida local de pytest con las ocho pruebas superadas ni una ejecución verde de GitHub Actions.** La existencia del workflow no demuestra por sí misma que la CI esté aprobada.

**Recomendación.** Añadir progresivamente pruebas con datos sintéticos y mocks, evitando que el CI dependa de la base local, tokens de e·sios o ejecución del pipeline.

### INC-15 — Programación nocturna y disponibilidad de Windows

**Situación.** Se planteó una ejecución automática diaria a las 02:00, pero el ordenador puede estar apagado y el objetivo académico era documentar la configuración, no mantenerla activa.

**Decisión.** Incluir `scripts/ejecutar_diario.cmd` y `scripts/programar_pipeline.ps1` como **propuesta de despliegue**, sin registrar realmente la tarea en Windows.

**Precisión.** El Programador de tareas no puede ejecutar el pipeline mientras el PC está completamente apagado. Puede recuperarse una ejecución omitida al volver a estar disponible si así se configura; la hora efectiva de emisión debe registrarse sin simular que se ejecutó a las 02:00.

**Estado.** Configuración preparada; ejecución programada en el sistema operativo no activada ni validada.

## 8. Decisiones arquitectónicas relevantes

| Decisión | Justificación | Consecuencia |
|---|---|---|
| Mantener Ridge V1 | Resultado comparativo y menor complejidad | No reentrenar automáticamente sin nueva evidencia |
| Separar entrenamiento de inferencia | Evitar que actualizar datos cambie silenciosamente el modelo | Modelo publicado y predicciones más trazables |
| Preservar pronósticos existentes | Permitir comparación honesta con valores reales | Evitar reescritura retrospectiva |
| Utilizar PostgreSQL existente en Docker | Evitar duplicar grandes volúmenes durante el TFM | Necesita base cargada en el anfitrión |
| Versionar modelo final y metadatos pequeños | Facilitar reproducción parcial del entorno | Datos históricos masivos siguen excluidos |
| Mantener entregas en `docs/entregas/` | Documentar la evolución académica | Separar evidencias de manuales técnicos |
| No introducir Kubernetes por obligación | Complejidad innecesaria para dos servicios locales | Docker Compose suficiente para el alcance validado |
| Automatización a las 02:00 como propuesta | Cumplir objetivo documental sin depender de un PC encendido | No atribuir ejecuciones reales inexistentes |

## 9. Verificaciones pendientes antes de la entrega

- [ ] Ejecutar `python -m pytest ml-service/tests -q` y guardar el resultado obtenido.
- [ ] Subir el repositorio y comprobar el estado de los trabajos de GitHub Actions.
- [ ] Verificar visualmente las cinco páginas desde `http://localhost:8080`.
- [ ] Comprobar la generación de una predicción realmente nueva en un escenario controlado.
- [ ] Revisar el contrato y el control de acceso de cualquier endpoint que active procesos con escritura.
- [ ] Verificar documentalmente la unidad física de los indicadores de generación; no deducirla solo por la coincidencia numérica.
- [ ] Comprobar que `.env`, credenciales, logs y datos voluminosos no se incorporan al commit.
- [ ] Documentar las versiones exactas del entorno si se exige reproducibilidad binaria.

## 10. Cómo citar estas experiencias en la memoria del TFM

Una manera rigurosa de redactar los resultados es distinguir **problema → diagnóstico → intervención → prueba → limitación**. Ejemplos:

> *Se detectó una discordancia entre los campos esperados por la interfaz y los devueltos por el servicio territorial. La solución consistió en normalizar el contrato API e incorporar un catálogo de nombres oficiales obtenido de e·sios. La mejora se verificó comprobando que el endpoint devolvía «Almería» y «Cádiz» para los identificadores 22 y 23.*

> *La construcción de las imágenes Docker no se consideró evidencia suficiente de despliegue. Se verificó además el arranque de FastAPI, la conexión a PostgreSQL desde el contenedor y dos consultas HTTP realizadas a través del proxy Nginx.*

> *La igualdad entre el dato de e·sios y el almacenado en PostgreSQL confirmó la conservación del valor numérico de una observación, pero no se utilizó como prueba de su unidad física.*

Estas formulaciones son más defendibles que afirmar de forma genérica que «todo funciona» sin delimitar qué se comprobó.

---

### Documentación relacionada

- [README general](../../README.md)
- [Índice de documentación](../README.md)
- [Backend](README_BACKEND.md)
- [Frontend](README_FRONTEND.md)
- [Docker](README_DOCKER.md)
- [Datos y modelo](README_DATOS_MODELO.md)
- [Calidad y operación](README_CALIDAD_OPERACION.md)

**Nota editorial:** este registro resume el trabajo y las salidas examinadas durante el desarrollo. Antes de usar cifras de evaluación o afirmar ejecución de pruebas en la memoria definitiva, conviene adjuntar los informes, logs o capturas correspondientes como evidencias.
