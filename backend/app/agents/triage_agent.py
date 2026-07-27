"""
Agente de Triage: el punto de mayor riesgo clínico del sistema. Por eso está
deliberadamente aislado del agente conversacional, con:
  1. Prompt corto y estricto (menos superficie para desviarse).
  2. Contexto obligatorio de protocolos recuperados por RAG (no puede
     clasificar "de memoria").
  3. Salida forzada vía tool_choice — el modelo SOLO puede responder
     llamando a la función, nunca con texto libre. Esto es lo que garantiza
     que "triage" sea siempre uno de los 4 valores válidos.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.agents.llm_client import call_with_tool
from app.rag.retriever import buscar_protocolos_relevantes

SYSTEM_PROMPT = """Eres un sistema de clasificación de triage clínico de Emermédica. \
Tu ÚNICA función es asignar un nivel de triage (I, II, III o IV) según los síntomas \
reportados y los protocolos de referencia que se te entregan como contexto.

REGLAS ESTRICTAS:
- NO emitas diagnósticos médicos. Solo clasificas prioridad de atención.
- Debes basar tu clasificación EXCLUSIVAMENTE en los criterios de los protocolos \
entregados como contexto. Si los síntomas no encajan claramente, usa el criterio \
más conservador (prioriza más alto) y dilo en la justificación.
- Niveles válidos: I (Emergencia inmediata), II (Urgente), III (Prioritario), \
IV (No urgente).
- especialidadSugerida debe ser una sugerencia general (ej. "Medicina General", \
"Medicina Interna", "Urgencias"), nunca un diagnóstico específico.
- Sé conservador: ante ambigüedad entre dos niveles, elige el de mayor prioridad.
"""

TRIAGE_TOOL = {
    "name": "clasificar_triage",
    "description": "Clasifica el nivel de triage del paciente según los síntomas y protocolos entregados.",
    "input_schema": {
        "type": "object",
        "properties": {
            "triage": {
                "type": "string",
                "enum": ["I", "II", "III", "IV"],
                "description": "Nivel de triage asignado.",
            },
            "especialidadSugerida": {
                "type": "string",
                "description": "Especialidad médica general sugerida para la atención (no diagnóstico).",
            },
            "justificacionClinica": {
                "type": "string",
                "description": "Justificación breve citando qué criterio del protocolo aplicó.",
            },
        },
        "required": ["triage", "especialidadSugerida", "justificacionClinica"],
    },
}

PRIORIDAD_POR_NIVEL = {
    "I": "Emergencia inmediata",
    "II": "Urgente",
    "III": "Prioritario",
    "IV": "No urgente",
}


def clasificar(sintomas: List[str]) -> Dict[str, Any]:
    """
    Clasifica el triage a partir de la lista de síntomas/datos recolectados.
    Hace RAG sobre los protocolos y fuerza al LLM a citar solo dentro de ese
    contexto.
    """
    query = " ".join(sintomas) if sintomas else "síntomas no especificados"
    fragmentos = buscar_protocolos_relevantes(query, k=4)

    contexto_protocolos = "\n\n---\n\n".join(
        f"[Fuente: {f['fuente']}]\n{f['texto']}" for f in fragmentos
    )
    fuentes = sorted({f["fuente"] for f in fragmentos})

    user_message = (
        f"Síntomas reportados por el paciente:\n- " + "\n- ".join(sintomas) +
        f"\n\nProtocolos de referencia recuperados (RAG):\n{contexto_protocolos}"
    )

    resultado = call_with_tool(
        system_prompt=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        tool_schema=TRIAGE_TOOL,
    )

    resultado["prioridad"] = PRIORIDAD_POR_NIVEL[resultado["triage"]]
    resultado["protocolosConsultados"] = fuentes
    return resultado
