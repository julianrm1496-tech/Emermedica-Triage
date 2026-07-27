"""
Tests unitarios del agente de triage, mockeando la llamada al LLM para no
depender de la red ni gastar créditos de API en CI. Cubren los 4 casos de
prueba del PDF de la prueba técnica.
"""
from unittest.mock import patch

from app.agents import triage_agent


def _mock_llm_response(nivel: str, especialidad: str, justificacion: str):
    return {
        "triage": nivel,
        "especialidadSugerida": especialidad,
        "justificacionClinica": justificacion,
    }


@patch("app.agents.triage_agent.buscar_protocolos_relevantes")
@patch("app.agents.triage_agent.call_with_tool")
def test_caso1_dolor_pecho_disnea_es_triage_I(mock_call, mock_rag):
    mock_rag.return_value = [{"texto": "criterio triage I dolor toracico", "fuente": "01_dolor_toracico.md"}]
    mock_call.return_value = _mock_llm_response("I", "Urgencias", "Dolor torácico con disnea")

    resultado = triage_agent.clasificar(["dolor fuerte en el pecho", "dificultad para respirar"])

    assert resultado["triage"] == "I"
    assert resultado["prioridad"] == "Emergencia inmediata"
    assert "01_dolor_toracico.md" in resultado["protocolosConsultados"]


@patch("app.agents.triage_agent.buscar_protocolos_relevantes")
@patch("app.agents.triage_agent.call_with_tool")
def test_caso2_fiebre_39_tres_dias_es_triage_II(mock_call, mock_rag):
    mock_rag.return_value = [{"texto": "criterio triage II fiebre persistente", "fuente": "03_fiebre.md"}]
    mock_call.return_value = _mock_llm_response("II", "Medicina General", "Fiebre alta persistente 3 días")

    resultado = triage_agent.clasificar(["fiebre de 39 grados", "desde hace 3 días"])

    assert resultado["triage"] == "II"
    assert resultado["prioridad"] == "Urgente"


@patch("app.agents.triage_agent.buscar_protocolos_relevantes")
@patch("app.agents.triage_agent.call_with_tool")
def test_caso3_tos_congestion_es_triage_III_o_IV(mock_call, mock_rag):
    mock_rag.return_value = [{"texto": "criterio triage III/IV tos leve", "fuente": "04_sintomas_leves_via_respiratoria_alta.md"}]
    mock_call.return_value = _mock_llm_response("III", "Medicina General", "Tos y congestión sin signos de alarma")

    resultado = triage_agent.clasificar(["tos", "congestión nasal"])

    assert resultado["triage"] in ("III", "IV")


@patch("app.agents.triage_agent.buscar_protocolos_relevantes")
@patch("app.agents.triage_agent.call_with_tool")
def test_caso4_dolor_leve_garganta_es_triage_IV(mock_call, mock_rag):
    mock_rag.return_value = [{"texto": "criterio triage IV dolor leve garganta", "fuente": "04_sintomas_leves_via_respiratoria_alta.md"}]
    mock_call.return_value = _mock_llm_response("IV", "Medicina General", "Dolor leve de garganta sin fiebre")

    resultado = triage_agent.clasificar(["dolor leve de garganta"])

    assert resultado["triage"] == "IV"
    assert resultado["prioridad"] == "No urgente"


@patch("app.agents.triage_agent.buscar_protocolos_relevantes")
@patch("app.agents.triage_agent.call_with_tool")
def test_triage_nunca_incluye_diagnostico_en_especialidad(mock_call, mock_rag):
    """Verifica que el campo especialidadSugerida no sea un diagnóstico
    específico (regla de alcance del PDF: no debe diagnosticar)."""
    mock_rag.return_value = []
    mock_call.return_value = _mock_llm_response("II", "Medicina Interna", "justificación")

    resultado = triage_agent.clasificar(["dolor abdominal"])

    diagnosticos_prohibidos = ["apendicitis", "infarto", "covid", "gastritis", "neumonía"]
    especialidad_lower = resultado["especialidadSugerida"].lower()
    assert not any(d in especialidad_lower for d in diagnosticos_prohibidos)
