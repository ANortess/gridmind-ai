"""Router HTTP del agente. Configuración de uso local / demostración de TFM."""

import logging
import os
import re
import time
from collections import defaultdict, deque
from threading import Lock
from uuid import UUID, uuid4

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from agente_datos import ROOT

load_dotenv(ROOT / ".env")
router = APIRouter(prefix="/agente", tags=["Agente IA"])
_logger = logging.getLogger("gridmind.agente.api")
_llamadas = defaultdict(deque)
_limite_lock = Lock()


class PreguntaAgente(BaseModel):
    pregunta: str = Field(..., min_length=2, max_length=600)
    sesion: str | None = Field(default=None, max_length=36)


def _sesion_valida(valor):
    if valor is None:
        return str(uuid4())
    try:
        identificador = UUID(valor)
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(422, "La sesión debe ser un UUID válido.") from exc
    if str(identificador) != valor.lower():
        raise HTTPException(422, "La sesión debe usar el formato UUID habitual.")
    return str(identificador)


def _control_cuota(ip):
    ahora = time.monotonic()
    with _limite_lock:
        cola = _llamadas[ip]
        while cola and ahora - cola[0] > 60:
            cola.popleft()
        if len(cola) >= 10:
            raise HTTPException(429, "Máximo 10 consultas al minuto. Inténtalo más tarde.")
        cola.append(ahora)
        if len(_llamadas) > 2048:
            for clave in list(_llamadas):
                if not _llamadas[clave] or ahora - _llamadas[clave][-1] > 120:
                    del _llamadas[clave]


@router.get("/estado")
def estado_agente():
    clave = os.getenv("GEMINI_API_KEY", "").strip()
    return {
        "servicio": "gridmind-assistant",
        "configurado": bool(clave and not clave.startswith("CAMBIAR_")),
        "fuentes": [
            "catálogo de los 12 indicadores de GridMind AI",
            "históricos de los 12 indicadores en PostgreSQL",
            "geo_id disponibles por indicador",
            "comparación territorial de generación medida (10037 y 10043)",
            "comparación internacional de precios SPOT",
            "predicciones SPOT diarias y semanales ya guardadas",
        ],
        "modo": "solo lectura",
    }


@router.post("/preguntar")
def preguntar_agente(entrada: PreguntaAgente, request: Request):
    pregunta = entrada.pregunta.strip()
    if len(pregunta) < 2 or not re.search(r"\w", pregunta, re.UNICODE):
        raise HTTPException(422, "Escribe una pregunta con texto.")
    clave = os.getenv("GEMINI_API_KEY", "").strip()
    if not clave or clave.startswith("CAMBIAR_"):
        raise HTTPException(
            503,
            "El asistente de IA no está configurado. Añade GEMINI_API_KEY en el .env del backend.",
        )
    sesion = _sesion_valida(entrada.sesion)
    _control_cuota(request.client.host if request.client else "local")
    try:
        from agente_grafo import obtener_servicio
        return obtener_servicio().preguntar(pregunta, sesion)
    except Exception as exc:
        _logger.warning("Error del agente (%s)", type(exc).__name__)
        raise HTTPException(
            503,
            "No ha sido posible consultar Gemini en este momento. Revisa modelo, cuota y conexión.",
        ) from exc
