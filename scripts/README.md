# Scripts operativos — GridMind AI

Este directorio reúne los scripts auxiliares y operativos utilizados para gestionar el ciclo de vida de los datos energéticos de GridMind AI.

Incluye tareas de ingesta desde e·sios, transformación y limpieza, auditoría de datos, importación a PostgreSQL, evaluación de predicciones y automatización de procesos.

Los scripts se mantienen agrupados en un único directorio para facilitar su localización y ejecución desde la raíz del proyecto.

## 1. Estructura

```text
scripts/
├── actualizar_datos.py
├── auditar_datos.py
├── buscar_dias_demo.py
├── construir_gold.py
├── consultar_metadatos_generacion.py
├── consultar_valor_generacion.py
├── descargar_esios.py
├── ejecutar_diario.cmd
├── evaluar_dias_demo.py
├── importar_postgres.py
├── inspeccionar_metadatos.py
├── limpiar_datos.py
├── mantener_historico.py
├── pipeline.py
├── programar_pipeline.ps1
├── registrar_agente.py
├── rutina_diaria.py
└── unir_indicadores.py
```

## 2. Inventario de scripts

### 2.1. Ingesta y actualización de datos

| Script | Responsabilidad |
|---|---|
| `descargar_esios.py` | Descarga datos y recursos de e·sios. |
| `actualizar_datos.py` | Gestiona la actualización de los datos del proyecto. |

Estos scripts forman parte de la entrada de información al sistema.

Su ejecución puede depender de la disponibilidad de los servicios externos, las credenciales configuradas y los parámetros de consulta.

### 2.2. Limpieza y transformación

| Script | Responsabilidad |
|---|---|
| `limpiar_datos.py` | Realiza tareas de limpieza y tratamiento de datos. |
| `construir_gold.py` | Construye la capa Gold de datos procesados. |
| `unir_indicadores.py` | Integra o combina información de diferentes indicadores. |

Estas operaciones permiten preparar los datos para su utilización posterior en análisis, almacenamiento y modelización.

### 2.3. Auditoría y metadatos

| Script | Responsabilidad |
|---|---|
| `auditar_datos.py` | Realiza comprobaciones de calidad e integridad de los datos. |
| `inspeccionar_metadatos.py` | Permite examinar los metadatos disponibles. |
| `consultar_metadatos_generacion.py` | Consulta información descriptiva de los indicadores de generación. |

Estos scripts facilitan la comprobación de la información disponible y ayudan a detectar problemas antes de utilizar los datos.

### 2.4. Base de datos

| Script | Responsabilidad |
|---|---|
| `importar_postgres.py` | Gestiona la importación de datos a PostgreSQL. |
| `mantener_historico.py` | Gestiona tareas de mantenimiento y conservación del histórico. |

Las operaciones sobre PostgreSQL deben realizarse con las credenciales adecuadas y verificando previamente el alcance de cada ejecución.

Se recomienda disponer de una copia de seguridad antes de realizar operaciones que puedan modificar o eliminar registros.

### 2.5. Evaluación y demostración

| Script | Responsabilidad |
|---|---|
| `buscar_dias_demo.py` | Busca días adecuados para las demostraciones del proyecto. |
| `evaluar_dias_demo.py` | Evalúa los resultados asociados a los días seleccionados. |
| `consultar_valor_generacion.py` | Permite consultar valores de generación. |

Estos scripts complementan la evaluación y preparación de resultados para las demostraciones de GridMind AI.

### 2.6. Pipeline y automatización

| Script | Responsabilidad |
|---|---|
| `pipeline.py` | Orquesta las tareas del pipeline de datos y predicciones. |
| `rutina_diaria.py` | Agrupa operaciones asociadas a la rutina diaria. |
| `ejecutar_diario.cmd` | Permite lanzar la ejecución diaria desde Windows. |
| `programar_pipeline.ps1` | Prepara la programación del pipeline mediante PowerShell. |

La automatización permite reducir la intervención manual en las tareas periódicas.

La existencia de los scripts de programación no significa que la tarea esté registrada o activada en el sistema operativo.

La programación debe comprobarse expresamente en el Programador de tareas de Windows.

### 2.7. Integración del agente

| Script | Responsabilidad |
|---|---|
| `registrar_agente.py` | Script auxiliar relacionado con el registro e integración del router del agente en la API. |

Este script está relacionado con la incorporación de GridMind Assistant a FastAPI.

Una vez integrado el router, no es necesario ejecutarlo en cada arranque del servicio. Antes de volver a utilizarlo, conviene comprobar su implementación para evitar modificaciones repetidas de `api.py`.

La arquitectura completa del asistente se documenta en `docs/guias/README_AGENTE.md`.

## 3. Flujo general de trabajo

La organización funcional del proyecto puede representarse de la siguiente manera:

```text
           e·sios / Red Eléctrica
                    |
                    v
          descargar_esios.py
                    |
                    v
          actualizar_datos.py
                    |
                    v
          limpiar_datos.py
                    |
                    v
           unir_indicadores.py
                    |
                    v
           construir_gold.py
                    |
                    v
           importar_postgres.py
                    |
                    v
              PostgreSQL
                    |
          +---------+---------+
          |                   |
          v                   v
     FastAPI / React     Modelos Ridge
                              |
                              v
                       Predicciones JSON
                              |
                              v
                      Seguimiento y análisis
```

Este esquema representa las principales áreas funcionales, no una secuencia obligatoria de ejecución de todos los scripts.

El orden concreto, las dependencias y las operaciones realizadas por cada fase vienen determinados por la implementación de `pipeline.py` y los módulos correspondientes.

## 4. Ejecución

Los scripts se encuentran en `scripts/` y se ejecutan normalmente desde la raíz del repositorio.

Ejemplo:

```powershell
python scripts/descargar_esios.py
```

Para ejecutar el pipeline:

```powershell
python scripts/pipeline.py
```

Para realizar tareas de inspección:

```powershell
python scripts/inspeccionar_metadatos.py
```

Para lanzar la rutina diaria:

```powershell
python scripts/rutina_diaria.py
```

Los argumentos, requisitos y parámetros específicos deben comprobarse en cada implementación antes de ejecutar el script.

No todos los scripts necesitan las mismas dependencias ni utilizan las mismas fuentes.

## 5. Automatización en Windows

El proyecto incorpora dos archivos auxiliares para la ejecución programada:

- `ejecutar_diario.cmd`: punto de entrada para lanzar la rutina desde Windows.
- `programar_pipeline.ps1`: configuración de la programación mediante PowerShell.

La programación diaria está preparada como mecanismo de automatización opcional.

Antes de activarla se debe verificar:

1. Que el entorno virtual Python existe y tiene las dependencias instaladas.
2. Que las rutas utilizadas por los scripts son correctas.
3. Que las variables de entorno están disponibles.
4. Que PostgreSQL está accesible.
5. Que las operaciones de actualización y predicción terminan correctamente.
6. Que los logs permiten identificar errores de ejecución.

La programación no debe confundirse con un reentrenamiento automático del modelo Ridge.

## 6. Configuración y dependencias

La ejecución de las tareas puede requerir:

- Python y las dependencias del proyecto.
- Entorno virtual correctamente configurado.
- Variables de entorno definidas en `.env`.
- Credenciales de acceso a e·sios cuando corresponda.
- Conexión a PostgreSQL para las operaciones de base de datos.
- Rutas de acceso a los datos procesados y artefactos de machine learning.

El archivo `.env` contiene configuración sensible y no debe incorporarse al repositorio.

Para conocer las variables esperadas, consultar `.env.example` y la implementación de cada script.

## 7. Buenas prácticas

- Ejecutar los scripts desde la raíz del proyecto cuando sus rutas relativas así lo requieran.
- Comprobar las dependencias antes de ejecutar una tarea.
- No ejecutar procesos de importación o mantenimiento sin revisar previamente su alcance.
- Conservar los datos históricos y los resultados de evaluación.
- Verificar los resultados después de cada ejecución.
- Mantener las credenciales fuera del código fuente.
- Registrar incidencias y cambios relevantes.
- No activar tareas programadas sin haber validado previamente su ejecución manual.
- Evitar ejecutar simultáneamente procesos que puedan modificar los mismos datos.

## 8. Relación con el resto de GridMind AI

Los scripts trabajan conjuntamente con el resto de componentes:

| Componente | Relación |
|---|---|
| `data/` | Capas de almacenamiento y datos procesados. |
| `ml-service/` | Entrenamiento, inferencia, modelos y predicciones. |
| PostgreSQL | Almacenamiento de mediciones históricas. |
| `frontend/` | Visualización de los resultados mediante React. |
| `docs/` | Documentación técnica y registro de decisiones. |

## 9. Mantenimiento

Al incorporar un nuevo script:

1. Asignarle un nombre descriptivo.
2. Documentar su responsabilidad.
3. Identificar las dependencias y variables necesarias.
4. Especificar si modifica datos o solamente los consulta.
5. Comprobar que puede ejecutarse en el entorno previsto.
6. Actualizar este inventario.

No se recomienda crear subdirectorios adicionales mientras el volumen y la complejidad de los scripts puedan gestionarse adecuadamente desde este directorio.

---

**GridMind AI · Trabajo Fin de Máster**

Ingesta, transformación, mantenimiento y automatización de datos energéticos.