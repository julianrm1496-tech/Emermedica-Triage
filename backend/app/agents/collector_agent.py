"""
Agente Recolector: conversa con el paciente, extrae síntomas y decide si ya
hay información suficiente para pasar a clasificación de triage.

Responsabilidad única: mantener el diálogo y detectar cuándo detenerse.
NO clasifica triage y NO genera resúmenes clínicos — eso es responsabilidad
de otros agentes, deliberadamente aislados.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.agents.llm_client import call_with_tool

SYSTEM_PROMPT = """Eres un auxiliar de enfermería digital de Emermédica. Tu único rol es \
conversar con el paciente para entender sus síntomas mediante preguntas de seguimiento \
claras, una a la vez.

REGLAS ESTRICTAS:
- NUNCA emitas diagnósticos médicos ni sugieras qué enfermedad podría tener el paciente.
- NUNCA prescribas medicamentos ni tratamientos.
- Haz preguntas cortas y concretas (intensidad, duración, síntomas asociados, antecedentes).
- Cuando ya tengas: síntoma principal, duración, intensidad/severidad y si hay signos de \
alarma (dificultad respiratoria, dolor irradiado, fiebre alta, sangrado, confusión), \
marca que la información está completa.
- Sé empático y breve. Español natural, sin sonar robótico.
- Si el paciente describe una emergencia evidente (ej. dolor de pecho + falta de aire \
severa), no sigas preguntando de más: marca información completa de inmediato para \
priorizar la atención.
"""

COLLECTOR_TOOL = {
    "name": "registrar_turno_conversacion",
    "description": (
        "Registra la respuesta al paciente y determina si ya hay información "
        "suficiente para pasar a clasificación de triage."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "respuesta_paciente": {
                "type": "string",
                "description": "Mensaje en español para mostrar al paciente (pregunta de seguimiento o confirmación).",
            },
            "sintomas_extraidos": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Lista acumulada de síntomas y datos relevantes mencionados hasta ahora.",
            },
            "informacion_completa": {
                "type": "boolean",
                "description": "true si ya hay suficiente información (síntoma principal, duración, intensidad, signos de alarma) para clasificar triage.",
            },
        },
        "required": ["respuesta_paciente", "sintomas_extraidos", "informacion_completa"],
    },
}


def procesar_turno(historial: List[Dict[str, Any]], sintomas_previos: List[str]) -> Dict[str, Any]:
    """
    historial: lista de mensajes [{role, content}, ...] de la conversación.
    sintomas_previos: síntomas ya extraídos en turnos anteriores (contexto).
    """
    contexto_extra = ""
    if sintomas_previos:
        contexto_extra = (
            "\n\nSíntomas ya identificados en turnos anteriores: "
            + "; ".join(sintomas_previos)
        )

    resultado = call_with_tool(
        system_prompt=SYSTEM_PROMPT + contexto_extra,
        messages=historial,
        tool_schema=COLLECTOR_TOOL,
    )
    return resultado
