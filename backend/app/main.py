"""
Emermédica - Asistente Inteligente de Triage
API principal con los 3 endpoints requeridos: /chat, /triage, /atencion.
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agents import graph
from app.agents.llm_client import MODEL_NAME, LLMClientError
from app.db import audit
from app.schemas.models import (
    AtencionMedica,
    AtencionRequest,
    ChatRequest,
    ChatResponse,
    ErrorResponse,
    TriageRequest,
    TriageResult,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("emermedica.triage")

app = FastAPI(
    title="Emermédica - Asistente Inteligente de Triage",
    description="Auxiliar de enfermería digital: captura de síntomas, clasificación de "
    "triage y generación de atención médica estructurada. No emite diagnósticos médicos.",
    version="1.0.0",
)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    audit.init_db()
    logger.info("Base de datos de auditoría inicializada.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse, responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def chat(request: ChatRequest) -> ChatResponse:
    try:
        resultado = graph.ejecutar_turno_chat(request.session_id, request.message)
        audit.registrar_evento(request.session_id, "/chat", exito=True)
        return ChatResponse(session_id=request.session_id, **resultado)
    except LLMClientError as e:
        audit.registrar_evento(request.session_id, "/chat", exito=False, detalle=str(e))
        logger.error("Error de LLM en /chat: %s", e)
        raise HTTPException(status_code=502, detail="No fue posible procesar el mensaje en este momento.")
    except Exception as e:  # manejo de errores genérico, sin exponer detalles internos
        audit.registrar_evento(request.session_id, "/chat", exito=False, detalle=str(e))
        logger.exception("Error inesperado en /chat")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")


@app.post("/triage", response_model=TriageResult, responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def triage(request: TriageRequest) -> TriageResult:
    try:
        resultado = graph.ejecutar_triage(request.session_id)
        audit.registrar_evento(request.session_id, "/triage", exito=True)
        return TriageResult(**resultado)
    except ValueError as e:
        audit.registrar_evento(request.session_id, "/triage", exito=False, detalle=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except LLMClientError as e:
        audit.registrar_evento(request.session_id, "/triage", exito=False, detalle=str(e))
        logger.error("Error de LLM en /triage: %s", e)
        raise HTTPException(status_code=502, detail="No fue posible clasificar el triage en este momento.")
    except Exception as e:
        audit.registrar_evento(request.session_id, "/triage", exito=False, detalle=str(e))
        logger.exception("Error inesperado en /triage")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")


@app.post("/atencion", response_model=AtencionMedica, responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def atencion(request: AtencionRequest) -> AtencionMedica:
    try:
        from app.agents.session_state import get_session
        session = get_session(request.session_id)

        if session.triage_resultado is None:
            resultado_triage = graph.ejecutar_triage(request.session_id)
        else:
            resultado_triage = session.triage_resultado

        resumen = graph.ejecutar_resumen(request.session_id)

        id_atencion = audit.registrar_atencion(
            session_id=request.session_id,
            resultado_triage=resultado_triage,
            resumen=resumen,
            num_sintomas=len(session.sintomas),
            modelo=MODEL_NAME,
        )
        audit.registrar_evento(request.session_id, "/atencion", exito=True)

        return AtencionMedica(
            id_atencion=id_atencion,
            fecha=datetime.now(timezone.utc),
            triage=resultado_triage["triage"],
            prioridad=resultado_triage["prioridad"],
            especialidadSugerida=resultado_triage["especialidadSugerida"],
            resumenClinico=resumen,
            sintomasReportados=session.sintomas,
            preguntasRealizadas=[m["content"] for m in session.historial if m["role"] == "assistant"],
        )
    except ValueError as e:
        audit.registrar_evento(request.session_id, "/atencion", exito=False, detalle=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except LLMClientError as e:
        audit.registrar_evento(request.session_id, "/atencion", exito=False, detalle=str(e))
        logger.error("Error de LLM en /atencion: %s", e)
        raise HTTPException(status_code=502, detail="No fue posible generar la atención médica en este momento.")
    except Exception as e:
        audit.registrar_evento(request.session_id, "/atencion", exito=False, detalle=str(e))
        logger.exception("Error inesperado en /atencion")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
