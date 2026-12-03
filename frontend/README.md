# Frontend de GridMind AI

Interfaz web de **GridMind AI**, desarrollada con **React + Vite**. Permite consultar indicadores energéticos, visualizar análisis históricos, explorar geografías y acceder a las predicciones y al asistente conversacional.

> Este archivo sustituye al README genérico generado por Vite. La galería de capturas se encuentra en `docs/imagenes/`, no dentro del frontend.

## Acceso rápido

- **[Documentación técnica completa](../docs/README.md)** — índice de guías y arquitectura.
- **[Galería de todas las capturas](../docs/imagenes/README.md)** — Inicio, Análisis, Datos, Geografía, Predicciones y Agente.
- **[Guía del frontend](../docs/guias/README_FRONTEND.md)** — páginas, componentes y llamadas a FastAPI.
- **[Guía del agente de IA](../docs/guias/README_AGENTE_IA.md)** — Gemini, LangGraph y herramientas de consulta.
- **[README principal](../README.md)** — visión general e instalación del proyecto.

## Áreas de la aplicación

| Área | Descripción |
|---|---|
| Inicio | Resumen del mercado y gráficos principales |
| Análisis | Evolución de precios, demanda y generación |
| Explorar datos | Catálogo de 12 indicadores, fechas y ámbitos geográficos |
| Geografía | Comparaciones territoriales de generación y precios entre países |
| Predicciones | Predicción diaria, semanal, seguimiento y evaluación histórica |
| GridMind Assistant | Consultas conversacionales de datos reales y predicciones ya guardadas |

## Desarrollo local

Con FastAPI arrancado por separado en `127.0.0.1:8000`:

```powershell
cd frontend
npm ci
npm run dev
```

La dirección habitual de Vite es `http://localhost:5173`. La URL de FastAPI se gestiona desde `src/utils.js` mediante `VITE_API_URL` (con valor local por defecto).

## Build

```powershell
cd frontend
npm run build
```

Para ejecutar toda la aplicación en contenedores, consultar la **[guía Docker](../docs/guias/README_DOCKER.md)**. En Docker, Nginx sirve el frontend y actúa como proxy para las rutas de FastAPI, incluida `/agente/`.

## Notas

- El navegador no debe recibir `GEMINI_API_KEY` ni otras credenciales privadas.
- Las predicciones mostradas son experimentales; no son precios reales ni importes de factura.
- La explicación completa de la arquitectura está en `docs/guias/`, para no duplicarla en este README.
