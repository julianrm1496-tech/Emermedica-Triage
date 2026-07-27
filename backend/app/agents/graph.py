"""
Orquestación multiagente con LangGraph. El grafo tiene 3 nodos con
responsabilidades aisladas (ver justificación de arquitectura en /docs):

  [collector] --(info completa?)--> [triage] --> [summary] --> fin
       ^
       | (info incompleta: vuelve a pedir más datos por el chat)

El endpoint /chat solo avanza el nodo "collector" en cada turno.
Los endpoints /triage y /atencion disparan explícitamente los nodos
correspondientes una vez el collector marca información completa,
manteniendo el control del flujo en el backend (no delegado al LLM).
"""
from __future__ import annotations

from typing import Any, Dict

from app.agents import collector_agent, summary_agent, triage_agent
from app.agents.session_state import SessionState, get_session


def ejecutar_turno_chat(session_id: str, mensaje_usuario: str) -> Dict[str, Any]:
    session = get_session(session_id)
    session.historial.append({"role": "user", "content": mensaje_usuario})

    resultado = collector_agent.procesar_turno(session.historial, session.sintomas)

    session.historial.append({"role": "assistant", "content": resultado["respuesta_paciente"]})
    session.sintomas = resultado.get("sintomas_extraidos", session.sintomas)
    session.listo_para_triage = resultado.get("informacion_completa", False)

    return {
        "reply": resultado["respuesta_paciente"],
        "fase": "listo_para_triage" if session.listo_para_triage else "recoleccion",
        "listo_para_triage": session.listo_para_triage,
    }


def ejecutar_triage(session_id: str) -> Dict[str, Any]:
    session: SessionState = get_session(session_id)
    if not session.sintomas:
        raise ValueError("No hay síntomas registrados para esta sesión. Use /chat primero.")

    resultado = triage_agent.clasificar(session.sintomas)
    session.triage_resultado = resultado
    return resultado


def ejecutar_resumen(session_id: str) -> str:
    session: SessionState = get_session(session_id)
    if session.resumen_clinico:
        return session.resumen_clinico
    resumen = summary_agent.generar_resumen(session.sintomas, session.historial)
    session.resumen_clinico = resumen
    return resumen
