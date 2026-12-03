# Frontend de GridMind AI

## 1. Tecnologías y ubicación

La interfaz se desarrolla en `frontend/` con **React + Vite**. Utiliza **Recharts** para visualizaciones y **lucide-react** para iconos. El frontend consume FastAPI: no accede directamente a PostgreSQL ni carga el modelo Ridge en el navegador.

Código principal: `frontend/src/App.jsx`, `frontend/src/main.jsx`, `frontend/src/components/`, `frontend/src/pages/`, `frontend/src/styles/`, `frontend/src/catalogo.js` y `frontend/src/utils.js`.

## 2. Páginas

| Componente | Ruta funcional en la interfaz | Funcionalidad |
|---|---|---|
| `Inicio.jsx` | Inicio | KPIs, evolución del precio SPOT, última observación |
| `Analisis.jsx` | Análisis energético | Pestañas Precios/Demanda/Generación y series históricas |
| `Datos.jsx` | Explorar datos | Catálogo de indicadores, zona, periodo y consulta detallada |
| `Geografia.jsx` | Geografía energética | Pestañas precios por países / generación territorial |
| `GeneracionTerritorial.jsx` | Subvista de geografía | Selector de 2–3 zonas, gráfico y comparativa |
| `Predicciones.jsx` | Predicciones | Inferencia diaria, histórico y seguimiento |

El cambio de páginas está coordinado por `App.jsx` y la navegación lateral de `Sidebar.jsx`. Conviene conservar las interfaces entre estos componentes al refactorizar.

## 3. Componentes reutilizables

- `components/Charts.jsx`: gráficos genéricos alimentados con datos normalizados.
- `components/Panel.jsx`: contenedores visuales, tarjetas `Metric` y estados `Status`.
- `components/Sidebar.jsx`: navegación entre áreas.
- `components/Chatbot.jsx`: asistente visual de la interfaz; sus capacidades deben describirse según lo implementado, no como un agente autónomo si no lo es.
- `catalogo.js`: catálogo de indicadores, funciones de zonas y consulta de históricos.
- `utils.js`: utilidades de formato, fechas, normalización de puntos y peticiones `apiGet`.

## 4. Datos y endpoints

Las páginas obtienen los datos de FastAPI mediante `apiGet(path, options)`, sin consultar directamente la base de datos. Algunas rutas relevantes:

```text
/dashboard/resumen?dias=7
/dashboard/serie-horaria?indicador_id=...&geo_id=...&desde=...&hasta=...
/geografia/comparacion?geo_ids=3&geo_ids=1&dias=7
/geografia/generacion/zonas?indicador_id=10037
/geografia/generacion/comparacion?indicador_id=10037&geo_ids=22&geo_ids=23&dias=7
/predicciones?fecha=YYYY-MM-DD
/predicciones/seguimiento?fecha=YYYY-MM-DD
```

**Fechas:** las comparaciones alinean horas en UTC. Las fechas presentadas al usuario pueden formatearse con `Europe/Madrid`, lo que incluye los cambios de horario de verano/invierno. No equiparar automáticamente «24 horas UTC» a «24 horas civiles españolas» en las fechas del cambio horario.

**Geografía:** el indicador 600 utiliza países definidos y sus nombres; los indicadores de generación 10037/10043 utilizan provincias/zonas y metadatos de e·sios. El `geo_id` no equivale por regla general a una provincia para todos los indicadores.

## 5. Configuración de la API según entorno

En `frontend/src/utils.js` se dispone de una base similar a:

```js
export const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
```

- **Desarrollo local Vite:** por defecto `http://127.0.0.1:8000`.
- **Docker:** en `Dockerfile.frontend` se construye con `VITE_API_URL=""`, lo que produce rutas relativas (`/dashboard/...`). Nginx recibe esas solicitudes en `localhost:8080` y las redirige internamente a `api:8000`.
- `VITE_*` se incorpora en **tiempo de build** de Vite; si cambia, hay que reconstruir la imagen de frontend.

No introducir secretos en variables `VITE_*`, porque pasan al bundle servido al navegador.

## 6. Desarrollo, compilación y verificación

```powershell
cd frontend
npm ci
npm run dev
npm run build
```

Comprobar manualmente:

1. Inicio: KPIs y curva SPOT.
2. Análisis: selector temporal y los tres temas.
3. Explorar: países del indicador 600 y provincias de generación sin etiquetas ambiguas.
4. Geografía: contraste territorial en las mismas horas UTC.
5. Predicciones: formularios, resultados e histórico/seguimiento.

Cuando una serie no tiene unidad física documentada, mostrar la limitación una sola vez y evitar asignar MWh por conjetura. No representar precios spot como tarifas domésticas.

## 7. Estilos y recursos

Los estilos se separan por sección en `frontend/src/styles/` (`Inicio.css`, `Analisis.css`, `Datos.css`, `Geografia.css`, `Predicciones.css`, etc.). Los iconos y recursos públicos residen en `frontend/public/`. Las imágenes académicas se almacenan aparte en `docs/imagenes/`.

[Documentación](../README.md) · [README principal](../../README.md)
