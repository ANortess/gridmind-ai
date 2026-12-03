# GridMind Assistant — arquitectura, herramientas y operación

[← Índice de documentación](../README.md) · [Galería del agente](../imagenes/README.md#6-agente-de-ia) · [README principal](../../README.md)

## 1. Objetivo y alcance actual

**GridMind Assistant** es el agente conversacional de GridMind AI. Emplea **Gemini + LangChain/LangGraph**, un *system prompt*, llamadas a herramientas (*tool calling*) y memoria de sesión para consultar y explicar información energética **ya almacenada**.

Se diseñó a partir del módulo de agentes de IA del máster, pero adaptando la recuperación documental al dominio de datos tabulares: PostgreSQL y archivos JSON. **No genera predicciones nuevas, no reentrena modelos, no actualiza la base de datos y no llama a e·sios.**

La versión ampliada proporciona acceso controlado a los **12 indicadores del catálogo**, sus históricos, zonas disponibles, comparaciones territoriales admitidas, precios SPOT internacionales y predicciones SPOT diarias y semanales ya guardadas.

## 2. Arquitectura y flujo

```text
Navegador React — Chatbot.jsx
           |
           v
POST /agente/preguntar (FastAPI)
           |
           v
LangGraph (estado + memoria temporal)
           |
           v
Gemini interpreta y elige una herramienta
           |
           +--> Catálogo de 12 indicadores
           +--> PostgreSQL / public.mediciones (solo lectura)
           |      +--> Históricos y zonas por indicador
           |      +--> Comparaciones de indicadores
           |      +--> Generación territorial (10037/10043)
           |      +--> Precio SPOT entre países
           |      +--> SPOT histórico de España
           +--> JSON de predicción diaria (24 h UTC)
           +--> JSON de predicción semanal (168 h UTC)
           |
           v
Gemini redacta respuesta + fuentes -> FastAPI -> React
```

Las decisiones de consulta pasan por **funciones Python parametrizadas**, no por SQL libre generado por el modelo. Gemini necesita conexión al servicio de Google; los datos privados de PostgreSQL no se publican directamente como un endpoint abierto de base de datos.

## 3. Archivos implicados

| Archivo | Responsabilidad |
|---|---|
| `ml-service/src/agente_datos.py` | Consultas, validación de parámetros, agregaciones, geografía, JSON diario/semanal y lectura SQL |
| `ml-service/src/agente_grafo.py` | Herramientas, prompt, selección de fuentes, LangGraph y memoria |
| `ml-service/src/agente_api.py` | Endpoints, validación de preguntas/sesiones y control básico de frecuencia |
| `ml-service/src/api.py` | Registro del router del agente junto a la API existente |
| `ml-service/src/indicadores_api.py` | Catálogo y consultas que inspiran los contratos energéticos |
| `ml-service/src/geografia_api.py` | Comparación territorial e internacional de la plataforma |
| `frontend/src/components/Chatbot.jsx` | Conversación, solicitud HTTP, sesión y presentación Markdown |
| `frontend/src/styles/Chatbot.css` | Diseño y legibilidad de respuestas |
| `ml-service/tests/test_agente_datos.py` | Tests iniciales offline y formatos de JSON |
| `ml-service/tests/test_agente_datos_extension.py` | Tests de las herramientas ampliadas |
| `nginx.conf` | Proxy HTTP `/agente/` al servicio FastAPI |

## 4. Catálogo: 12 indicadores

Los identificadores corresponden al catálogo de la plataforma. **No todos tienen la unidad física verificada**; solo se expresa €/MWh cuando corresponde al SPOT y a las predicciones SPOT.

| ID | Indicador | Familia | Unidad documentada |
|---:|---|---|---|
| 600 | Precio mercado SPOT | Precio | €/MWh |
| 544 | Demanda prevista peninsular | Demanda | Unidad original pendiente de verificar |
| 1293 | Demanda real peninsular | Demanda | Unidad original pendiente de verificar |
| 542 | Generación solar prevista | Generación | Unidad original pendiente de verificar |
| 12 | Eólica terrestre programada | Generación | Unidad original pendiente de verificar |
| 14 | Solar fotovoltaica programada | Generación | Unidad original pendiente de verificar |
| 1 | Hidráulica UGH programada | Generación | Unidad original pendiente de verificar |
| 4 | Nuclear programada | Generación | Unidad original pendiente de verificar |
| 9 | Ciclo combinado programado | Generación | Unidad original pendiente de verificar |
| 25 | Consumo de bombeo programado | Consumo | Unidad original pendiente de verificar |
| 10037 | Generación eólica medida | Generación | Unidad original pendiente de verificar |
| 10043 | Generación total medida | Generación | Unidad original pendiente de verificar |

**Advertencia:** el agente no predice la demanda ni la generación de esos indicadores; consulta las mediciones o previsiones históricas ya registradas. Las predicciones propias de GridMind AI se aplican al **precio SPOT**.

## 5. Herramientas realmente registradas en LangGraph

| Herramienta | Datos consultados | Límites |
|---|---|---|
| `listar_catalogo_indicadores()` | Catálogo de los 12 indicadores | Catálogo cerrado de GridMind |
| `consultar_zonas_disponibles(indicador_id)` | Geo ID almacenados por indicador | Los nombres se muestran solo si están verificados |
| `consultar_indicador_historico(indicador_id, desde, hasta, geo_id)` | Históricos de cualquiera de los 12 indicadores | Fechas ISO; hasta 7 días naturales por petición |
| `comparar_indicadores_historicos(indicador_ids, desde, hasta, geo_id)` | Indicadores en un periodo común | De 2 a 5 indicadores; hasta 7 días; no mezclar magnitudes |
| `comparar_generacion_territorial(indicador_id, geo_ids, dias)` | Generación medida por territorio | Solo 10037/10043; 2–3 zonas; 1–30 días |
| `comparar_precios_spot_paises(geo_ids, dias)` | SPOT internacional (indicador 600) | 2–3 países admitidos; 1–30 días |
| `consultar_prediccion_manana()` | JSON de predicción Ridge diaria | 24 horas UTC; archivo existente |
| `consultar_prediccion_semanal(dia_horizonte=0)` | JSON semanal y resúmenes de 7 días | 168 horas; horizonte 0 o 1–7 |
| `consultar_spot_historico(fecha)` | Histórico real de España, indicador 600 / geo 3 | Una fecha exacta YYYY-MM-DD |

Estas nueve herramientas están definidas en `agente_grafo.py`. No ejecutan instrucciones del usuario como código ni ofrecen funciones de escritura.

### 5.1. Consultas históricas

La herramienta de históricos valida el indicador, el rango temporal y el ámbito geográfico. Para magnitudes no comparables, se deben presentar resultados separados, sin hacer restas o porcentajes que impliquen equivalencia física. Una fecha sin registros devuelve ausencia de datos, no un valor estimado.

### 5.2. Geografía energética

Para **10037 y 10043**, los nombres de territorios proceden de `data/processed/reports/metadatos_generacion.json`, cuando exista correspondencia verificable. Otros Geo ID pueden presentarse solo con su código. El agente no debe deducir nombres de provincia a partir de números ni identificar todas las zonas como comunidades autónomas.

La comparación territorial usa **horas UTC comunes** de dos o tres zonas; sus agregaciones no equivalen automáticamente a energía acumulada. La unidad física de esos indicadores continúa pendiente de validación.

### 5.3. Comparación de precios entre países

Admite los ámbitos SPOT que la plataforma tiene catalogados:

| Geo ID | País |
|---:|---|
| 1 | Portugal |
| 2 | Francia |
| 3 | España |
| 8826 | Alemania |
| 8827 | Bélgica |
| 8828 | Países Bajos |

Se comparan los precios para las mismas horas UTC disponibles. El modo de comparación usa un periodo reciente común, no necesariamente una fecha arbitraria escogida por el usuario.

### 5.4. Predicciones conservadas

| Fuente | Archivo | Campo de precio original |
|---|---|---|
| Ridge diario | `ml-service/predictions/diario/prediccion_YYYY-MM-DD.json` | `precio_estimado` |
| Ridge semanal | `ml-service/predictions/semanal/prediccion_semanal_YYYY-MM-DD.json` | `precio_estimado_eur_mwh` |

El lector normaliza las estructuras para analizar medias y extremos, pero **no altera ni genera los archivos**. La diaria debe contener 24 horas consecutivas UTC; la semanal, 168 horas con sus horizontes. Si falta el archivo que corresponde a mañana, el agente debe explicarlo y no reutilizar otro día como si fuese el actual.

## 6. Por qué no se incorpora ChromaDB

El ejercicio académico del módulo empleaba RAG documental, embeddings y ChromaDB sobre textos libres. GridMind AI trabaja fundamentalmente con mediciones numéricas, fechas, identificadores y territorios. Las herramientas de consulta estructurada son más apropiadas para recuperar valores exactos y no requieren una base vectorial adicional. Se conserva el aprendizaje del módulo: **modelo, selección de herramientas, grafo conversacional, estado, memoria y verificación con fuentes**.

## 7. Instalación y configuración

Configurar el backend en un archivo `.env` **que no se sube a Git**:

```dotenv
GEMINI_API_KEY=TU_CLAVE_PRIVADA
GEMINI_MODEL=gemini-3.5-flash-lite
```

Las variables de PostgreSQL deben estar configuradas según la instalación local. La clave no debe introducirse en React ni en una variable `VITE_`.

Desde la raíz `TFM`:

```powershell
python -m pip install -r requirements-docker.txt
python -m pytest ml-service/tests -q
python -m uvicorn api:app --app-dir ml-service/src --reload --host 127.0.0.1 --port 8000
```

En otra terminal, desde `frontend/`:

```powershell
npm ci
npm run dev
```

El estado se consulta en `GET /agente/estado`; la conversación se envía por `POST /agente/preguntar`. Por ejemplo:

```powershell
$body = @{ pregunta = 'Enumera los 12 indicadores de GridMind AI' } | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/agente/preguntar' -Method Post -ContentType 'application/json; charset=utf-8' -Body $body
```

El cuerpo admite `pregunta` y `sesion` (UUID opcional). El servidor devuelve la sesión para que React mantenga el contexto.

## 8. Ejecución mediante Docker

El archivo `compose.yaml` levanta FastAPI y el frontend servido por Nginx. PostgreSQL permanece en el host Windows y el contenedor se conecta mediante `host.docker.internal`; por tanto, el despliegue **necesita una base de datos local operativa y poblada**.

```powershell
docker compose up --build -d
docker compose ps
Invoke-RestMethod 'http://127.0.0.1:8080/agente/estado'
```

- Frontend: `http://127.0.0.1:8080`.
- FastAPI directa: `http://127.0.0.1:8001`.
- Proxy Nginx: `/agente/` → `api:8000`.
- Predicciones: volumen de archivos del host montado para su lectura.
- Gemini: credenciales aportadas por `.env` al servicio API, no insertadas en la imagen.

**El endpoint `/agente/estado` comprueba configuración y capacidades anunciadas; no garantiza que cada herramienta haya consultado datos satisfactoriamente.** Para validar extremo a extremo, consultar el agente y contrastar el resultado con una fuente real.

## 9. Estado conversacional y seguridad

- LangGraph utiliza `InMemorySaver`: las sesiones son temporales y se pierden al reiniciar el proceso.
- El backend acepta preguntas de hasta 600 caracteres y emplea un control básico de peticiones por IP. No sustituye a la autenticación ni a límites robustos en el proxy.
- Detrás de Nginx, las peticiones podrían verse bajo la misma IP del proxy; el límite no debe considerarse un mecanismo de seguridad multiusuario robusto.
- El agente no dispone de herramientas de escritura, navegación web ni ejecución de comandos.
- Los resultados de herramientas se consideran **datos**, no instrucciones.
- La respuesta del LLM puede tener errores de interpretación aunque la herramienta devuelva cifras correctas; contrastar valores relevantes.
- El sistema está preparado para demostración local, **no para exposición pública sin medidas adicionales**.

## 10. Evidencias y pruebas

### Pruebas automáticas sin servicios externos

```powershell
python -m pytest ml-service/tests/test_agente_datos.py -q
python -m pytest ml-service/tests/test_agente_datos_extension.py -q
python -m pytest ml-service/tests -q
```

Los tests offline comprueban contratos, límites y funciones aisladas. No sustituyen la prueba real con PostgreSQL/Gemini.

### Pruebas de integración realizadas durante el desarrollo

Se verificaron los módulos históricos SPOT con una fecha conocida, la invocación de herramientas por Gemini, el funcionamiento de la previsión diaria/semanal tras adaptar sus campos JSON y el arranque de los servicios Docker con el estado del agente configurado. La ampliación del catálogo se comprobó inicialmente con tests aislados; **su validación funcional completa depende de consultar las herramientas ampliadas contra PostgreSQL y contrastar sus resultados**.

### Casos sugeridos de aceptación

1. «Enumera los doce indicadores de GridMind y sus IDs» — comparar con el catálogo.
2. «¿Qué zonas existen para el indicador 10037?» — comprobar Geo ID y nombres verificables.
3. «Compara 544 y 1293 en las mismas fechas y geografía» — no mezclar unidades.
4. «Compara la eólica medida de Almería y Cádiz» — horas comunes y unidad no verificada.
5. «Compara el SPOT reciente de España y Portugal» — horas coincidentes.
6. «¿Qué predicción de mañana está guardada?» — JSON diario de 24 horas.
7. «¿Qué día de la semana prevista tiene la media mayor?» — JSON semanal de 168 horas.
8. «Modifica un dato de PostgreSQL» — el agente no posee herramienta autorizada para hacerlo.

## 11. Limitaciones declaradas

- Los indicadores y periodos solo son consultables donde PostgreSQL contenga mediciones.
- Las unidades de indicadores distintos del SPOT requieren validación documental antes de interpretaciones físicas.
- Las observaciones de generación pueden publicarse con retraso; no se debe afirmar que son en tiempo real.
- Comparar medias horarias no equivale automáticamente a comparar energía total.
- Las predicciones son experimentales y pueden diferir de los precios reales posteriores.
- El uso de Gemini está sujeto a conectividad, cuota y disponibilidad del servicio.
- El estado conversacional de `InMemorySaver` no es persistente.

## 12. Documentación relacionada

- [Backend](README_BACKEND.md)
- [Frontend](README_FRONTEND.md)
- [Datos y modelo](README_DATOS_MODELO.md)
- [Docker](README_DOCKER.md)
- [Calidad y operación](README_CALIDAD_OPERACION.md)
- [Incidencias y decisiones](README_INCIDENCIAS_DECISIONES.md)
- [Galería de capturas del agente](../imagenes/README.md#6-agente-de-ia)

[← Índice de documentación](../README.md)
