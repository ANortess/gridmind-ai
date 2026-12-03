# Documentación de GridMind AI

Este directorio separa **la documentación técnica del producto** de **las evidencias académicas entregadas durante el TFM**.

## Manuales técnicos (`guias/`)

| Documento | Contenido |
|---|---|
| [Backend](guias/README_BACKEND.md) | FastAPI, routers, PostgreSQL, rutas y responsabilidades |
| [Frontend](guias/README_FRONTEND.md) | React, páginas, componentes, gráficos y llamadas a la API |
| [Docker](guias/README_DOCKER.md) | Imágenes, Compose, Nginx, variables y validaciones realizadas |
| [Datos y modelo](guias/README_DATOS_MODELO.md) | Ingesta, capas de datos, Ridge, seguimiento y limitaciones |
| [Calidad y operación](guias/README_CALIDAD_OPERACION.md) | Tests, GitHub Actions, automatización, seguridad y siguientes comprobaciones |
| [Incidencias y decisiones técnicas](guias/README_INCIDENCIAS_DECISIONES.md) | Problemas encontrados, causas, soluciones, decisiones arquitectónicas y lecciones aprendidas |

## Entregas académicas (`entregas/`)

Mantener las carpetas actuales **`02/`, `03/` y `04/`**, con los ejercicios y evidencias tal como se entregaron al profesor. Conservar su nomenclatura y fecha para acreditar la evolución del trabajo. Evitar mezclarlas con el código operativo o los manuales técnicos.

**¿Subirlas a GitHub?** Sí, si son documentos propios, no incluyen datos personales, credenciales, correcciones privadas o ficheros grandes innecesarios. Es razonable subir **una versión seleccionada** (PDF o memoria final de cada entrega) y conservar los materiales de trabajo voluminosos solo en local. No subir bases de datos ni datasets completos por el hecho de estar dentro de una entrega.

Una posible mejora futura, sin romper enlaces, es incluir un breve `README.md` en `entregas/` que resuma cada ejercicio y su relación con el TFM. No es necesario renombrar las carpetas `02`, `03` y `04`.

## Imágenes (`imagenes/`)

Guardar capturas y figuras reutilizables para la memoria y las guías. Ya existen `04_mockup_inicio.png` y `04_mockup_predicciones.png`; pueden conservarse con esos nombres para mantener la trazabilidad con la entrega 04.

## Criterios documentales

- Separar **validado**, **implementado pero pendiente de prueba** y **propuesta de despliegue**.
- Registrar la fuente e·sios, los indicadores y su unidad solo cuando esté verificada.
- Mantener la documentación alineada con los nombres y rutas reales del código.
- No publicar `.env`, claves de e·sios, contraseñas PostgreSQL ni datos masivos.

[Volver al README principal](../README.md)
