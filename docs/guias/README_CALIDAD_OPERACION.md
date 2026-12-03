# Calidad, integración continua y operación

## 1. Objetivo MLOps

El proyecto aplica las prácticas que aportan valor a un TFM: **código reproducible, pruebas, comparativas de modelos, inferencia trazable, artefactos conservados y despliegue documentado**. No se incluyen Kubernetes, agentes o reentrenamiento nocturno por obligación.

## 2. Pruebas locales

Las pruebas Python residen en `ml-service/tests/`. El fichero `test_gridmind.py` propuesto comprueba invariantes básicos: identificadores, conversión temporal, nombres geográficos, artefacto Ridge, OpenAPI y metadatos JSON.

```powershell
python -m pytest ml-service/tests -q
python -m compileall -q scripts ml-service/src ml-service/tests
```

> La creación del test y del workflow no equivale a una ejecución validada. Registrar el resultado real de `pytest` y añadir pruebas de cálculos, errores, selección temporal y caché sin usar datos de producción.

**Dependencias de pruebas:** `pytest`, `httpx` (para `fastapi.testclient.TestClient`) y las dependencias de la API, especialmente `psycopg2-binary`.

## 3. GitHub Actions

El workflow `.github/workflows/ci.yml` se ejecuta en `push` y `pull_request` y contiene tres trabajos:

| Trabajo | Comprobación |
|---|---|
| Python | Instalación, compilación y `pytest` |
| React | `npm ci` y `npm run build` |
| Docker | Construcción de las imágenes API y frontend |

No necesita conectarse al PostgreSQL local en pruebas unitarias, ni ejecutar el pipeline ni usar el token real de e·sios. Los resultados se deben verificar en la pestaña **Actions** del repositorio tras el primer push.

## 4. Automatización diaria propuesta

`script/pipeline.py` **no es la ruta**: el archivo real es `scripts/pipeline.py`. Este proceso encadena actualización de e·sios, auditoría, transformaciones, PostgreSQL, predicción del día siguiente y limpieza de archivos. Usa opciones de línea de comandos para omitir fases durante pruebas controladas.

La programación de Windows se entrega en:

- `scripts/ejecutar_diario.cmd` — lanzador y salida a un log.
- `scripts/programar_pipeline.ps1` — definición de una tarea diaria a las **02:00, hora local de Windows**.

El `.ps1` solo registra la tarea si alguien lo ejecuta; **no queda instalada por subir el repositorio**. Si el ordenador está apagado a las 02:00, la ejecución no se produce a esa hora; un inicio omitido puede recuperarse posteriormente según la configuración de Windows. Registrar siempre la hora real de emisión.

La opción `--sin-retencion` evita la poda temporal de registros de PostgreSQL; no desactiva necesariamente la limpieza de archivos de predicción.

## 5. Separación de operaciones

| Operación | Cuándo | Riesgo |
|---|---|---|
| Consultar dashboards | Uso normal | Solo lectura |
| Consultar metadatos | Validación puntual | Acceso externo |
| Generar nueva predicción | Cuando no existe caché | Escribe fichero |
| Ejecutar pipeline | Bajo demanda o tarea programada | Descargas, DB, ficheros |
| Entrenar modelos | Experimento explícito | Coste computacional; no parte del cron diario |

No incluir en CI ni en tests unitarios acciones contra PostgreSQL productivo o endpoints con escritura.

## 6. Seguridad y versionado

- Excluir `.env` y variables secretas reales; mantener `.env.example` sin credenciales.
- No subir `data/raw/`, `data/processed/silver/`, backups ni históricos masivos.
- Incluir `ml-service/models/modelo_final.joblib` (modelo publicado, 2.522 bytes comprobados) y `data/processed/reports/metadatos_generacion.json` (aprox. 7 KB), con excepciones explícitas en `.gitignore`.
- No ejecutar archivos `.joblib` de terceros: su carga mediante joblib/pickle requiere confianza en el origen.
- Mantener los informes académicos seleccionados en `ml-service/reports/` y las entregas previas en `docs/entregas/`.
- Revisar `git status --short`, `git diff --cached --stat` y `git diff --cached --name-only` antes de cada push.

## 7. Cierre recomendado

1. Confirmar `python -m pytest ml-service/tests -q` en local.
2. Confirmar que `npm run build` se ejecuta en `frontend/`.
3. Ejecutar `docker compose config --quiet` y las pruebas de endpoints con PostgreSQL preparado.
4. Verificar que `README.md`, `.env.example`, los manuales y los scripts están versionados.
5. Realizar el primer push y comprobar que la CI está verde; si falla, corregirla antes de describirla como validada.

[Documentación](../README.md) · [README principal](../../README.md)
