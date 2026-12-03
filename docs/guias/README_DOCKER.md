# Docker y despliegue de GridMind AI

## 1. Objetivo y alcance

El despliegue incorpora **dos contenedores**: API FastAPI (Python 3.11) y frontend React compilado (Nginx). **PostgreSQL NO se ejecuta en un contenedor Compose:** se reutiliza la base de datos `gridmind_ai` ya existente en el ordenador Windows.

```text
Navegador http://localhost:8080
           |
      frontend (Nginx:80)
           |
     proxy /dashboard/, /geografia/,
       /indicadores/, /predicciones,
       /sistema/
           |
        api (FastAPI:8000)
           |
   host.docker.internal:5432
           |
  PostgreSQL en Windows (gridmind_ai)
```

## 2. Archivos de infraestructura

| Archivo | Función |
|---|---|
| `Dockerfile.api` | Prepara Python 3.11, instala dependencias y arranca Uvicorn |
| `requirements-docker.txt` | Dependencias Python de la imagen API |
| `Dockerfile.frontend` | Construcción multi-stage: Node.js 22 + Nginx |
| `nginx.conf` | SPA React, proxy de rutas API y manejo de navegación |
| `compose.yaml` | Configura los servicios, puertos, variables y volúmenes |
| `.dockerignore` | Excluye secretos y carpetas grandes del contexto Docker |

La imagen API se ha construido e importó el módulo `api` correctamente. El artefacto `ml-service/models/modelo_final.joblib` estaba presente en la imagen (2.522 bytes). No se ha comprobado aún una inferencia nueva dentro de Docker.

## 3. Configuración segura

Crear un `.env` local a partir de `.env.example`:

```dotenv
PGHOST=localhost
PGPORT=5432
PGDATABASE=gridmind_ai
PGUSER=postgres
PGPASSWORD=CONTRASENA_LOCAL
ESIOS_API_TOKEN=TOKEN_LOCAL
```

`.env` debe permanecer ignorado por Git. En `compose.yaml` la API utiliza `env_file: .env`, y se configura `PGHOST: host.docker.internal`. Las contraseñas no deben escribirse en Dockerfiles ni en `compose.yaml`.

La configuración actual mapea `127.0.0.1:8080` al puerto 80 de Nginx y `127.0.0.1:8001` al puerto 8000 de FastAPI, evitando publicar los servicios directamente a interfaces externas.

## 4. Procedimiento reproducible (Windows con Docker Desktop)

```powershell
cd C:\ruta\al\TFM
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Abrir:

- Frontend: http://localhost:8080
- Swagger FastAPI: http://localhost:8001/docs

Prueba del proxy y de la conexión:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8080/dashboard/resumen?dias=1'
Invoke-RestMethod 'http://127.0.0.1:8080/geografia/generacion/zonas?indicador_id=10037'
docker compose exec api python -c "from predecir import conectar_postgres; c=conectar_postgres(); q=c.cursor(); q.execute('SELECT COUNT(*) FROM public.mediciones'); print(q.fetchone()[0]); c.close()"
```

Estos comandos fueron ejecutados durante el desarrollo y devolvieron datos reales, incluyendo **10.669.489 mediciones** en PostgreSQL en el momento de la comprobación. La cifra cambia si se actualiza la base y **no es un requisito fijo** de la aplicación.

Detener sin borrar datos: `docker compose down`. Volver a arrancar: `docker compose up -d`. Reconstruir tras cambios de frontend/API: `docker compose up --build -d`.

## 5. Dependencias del backend

`predecir.conectar_postgres()` importa `psycopg2`, de modo que la imagen debe instalar **`psycopg2-binary`**. No confundir con `psycopg[binary]`, correspondiente a psycopg v3. La imagen se probó tras corregir esta dependencia.

El contenedor del frontend se compila con `VITE_API_URL=""` para utilizar rutas relativas. El navegador no debe llamar a `http://api:8000`, porque ese nombre de servicio solo se resuelve en la red interna de Docker. Nginx actúa como proxy.

## 6. Persistencia y datos no incluidos

`compose.yaml` dispone de montajes de carpetas locales para predicciones y metadatos de informes. Los históricos `data/raw`, `data/processed/silver` y la base PostgreSQL no se empaquetan en la imagen. Se necesita provisionar esos datos para reproducir una demo completa en otro equipo.

El pipeline `scripts/pipeline.py` puede escribir datos y generar predicciones. **No se ha probado su ejecución completa desde el contenedor**, ni se ha configurado un servicio scheduler dentro de Compose. La automatización de Windows se entrega como código preparado y su activación es opcional.

## 7. Diagnóstico

```powershell
docker compose logs --tail=80 api
docker compose logs --tail=80 frontend
docker compose ps
docker compose config --quiet
```

- Si la API arranca pero falla la consulta: comprobar `.env`, PostgreSQL local, `host.docker.internal` y permisos.
- Si React muestra datos antiguos o falla el proxy: reconstruir frontend y revisar `VITE_API_URL` y `nginx.conf`.
- Si Nginx devuelve 502: confirmar que `api` está levantada y accesible.
- Si se pretende lanzar `/sistema/pipeline` a través de Nginx: revisar antes restricciones de origen/IP y permisos; no se considera validado en Docker.

## 8. Limitaciones para un despliegue público

Esta configuración demuestra **contenedorización local**, no una plataforma de producción en Internet. Un despliegue remoto requeriría autenticación, almacenamiento persistente, seguridad de red, secretos gestionados, observabilidad, gestión de certificados TLS y una estrategia de carga/restauración de PostgreSQL.

[Documentación](../README.md) · [README principal](../../README.md)
