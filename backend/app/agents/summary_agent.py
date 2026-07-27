"""
Agente de Resumen: toma el historial de conversación + resultado de triage
y genera el resumenClinico estructurado para la atención médica, en tercera
persona y tono clínico neutro, sin agregar diagnósticos ni interpretaciones
que el paciente no haya reportado.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.agents.llm_client import call_with_tool

SYSTEM_PROMPT = """Eres un asistente que redacta resúmenes clínicos breves y objetivos \
para el equipo médico de Emermédica, a partir de la conversación con el paciente.

REGLAS ESTRICTAS:
- Redacta en tercera persona, tono clínico neutro (ej. "Paciente masculino de 45 años \
refiere...").
- Incluye SOLO información que el paciente reportó explícitamente. No infieras ni \
agregues datos no mencionados.
- NO incluyas diagnósticos ni conclusiones médicas, solo la descripción objetiva de \
lo referido por el paciente.
- Máximo 4-5 frases.
"""

SUMMARY_TOOL = {
    "name": "generar_resumen_clinico",
    "description": "Genera el resumen clínico estructurado a partir de la conversación.",
    "input_schema": {
        "type": "object",
        "properties": {
            "resumenClinico": {
                "type": "string",
                "description": "Resumen clínico objetivo en tercera persona.",
            },
        },
        "required": ["resumenClinico"],
    },
}


def generar_resumen(sintomas: List[str], historial: List[Dict[str, Any]]) -> str:
    conversacion_texto = "\n".join(
        f"{'Paciente' if m['role'] == 'user' else 'Asistente'}: {m['content']}"
        for m in historial
    )
    user_message = (
        f"Síntomas identificados: {', '.join(sintomas)}\n\n"
        f"Transcripción de la conversación:\n{conversacion_texto}"
    )

    resultado = call_with_tool(
        system_prompt=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        tool_schema=SUMMARY_TOOL,
    )
    return resultado["resumenClinico"]
