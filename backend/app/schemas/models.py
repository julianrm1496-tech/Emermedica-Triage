"""
Esquemas Pydantic: contrato de datos de entrada/salida de la API.
Sirven como capa de validación de entradas (requisito de seguridad del PDF).
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class TriageNivel(str, Enum):
    I = "I"
    II = "II"
    III = "III"
    IV = "IV"


class Prioridad(str, Enum):
    EMERGENCIA_INMEDIATA = "Emergencia inmediata"
    URGENTE = "Urgente"
    PRIORITARIO = "Prioritario"
    NO_URGENTE = "No urgente"


NIVEL_A_PRIORIDAD = {
    TriageNivel.I: Prioridad.EMERGENCIA_INMEDIATA,
    TriageNivel.II: Prioridad.URGENTE,
    TriageNivel.III: Prioridad.PRIORITARIO,
    TriageNivel.IV: Prioridad.NO_URGENTE,
}


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def sanitize_message(cls, v: str) -> str:
        # Validación básica de entrada: elimina caracteres de control
        cleaned = "".join(ch for ch in v if ch.isprintable() or ch in "\n\t")
        if not cleaned.strip():
            raise ValueError("El mensaje no puede estar vacío.")
        return cleaned.strip()


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    fase: str  # "recoleccion" | "listo_para_triage"
    listo_para_triage: bool


class TriageRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)


class TriageResult(BaseModel):
    triage: TriageNivel
    prioridad: Prioridad
    especialidadSugerida: str
    resumenClinico: Optional[str] = None
    justificacionClinica: Optional[str] = None
    protocolosConsultados: List[str] = Field(default_factory=list)


class AtencionRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)


class AtencionMedica(BaseModel):
    id_atencion: str
    fecha: datetime
    triage: TriageNivel
    prioridad: Prioridad
    especialidadSugerida: str
    resumenClinico: str
    sintomasReportados: List[str]
    preguntasRealizadas: List[str]


class ErrorResponse(BaseModel):
    error: str
    detalle: Optional[str] = None
