import pytest
from pydantic import ValidationError

from app.schemas.models import ChatRequest, NIVEL_A_PRIORIDAD, TriageNivel, Prioridad


def test_chat_request_valido():
    req = ChatRequest(session_id="abc123", message="Me duele el pecho")
    assert req.message == "Me duele el pecho"


def test_chat_request_mensaje_vacio_falla():
    with pytest.raises(ValidationError):
        ChatRequest(session_id="abc123", message="   ")


def test_chat_request_sin_session_id_falla():
    with pytest.raises(ValidationError):
        ChatRequest(message="hola")


def test_mapeo_nivel_a_prioridad_completo():
    assert NIVEL_A_PRIORIDAD[TriageNivel.I] == Prioridad.EMERGENCIA_INMEDIATA
    assert NIVEL_A_PRIORIDAD[TriageNivel.II] == Prioridad.URGENTE
    assert NIVEL_A_PRIORIDAD[TriageNivel.III] == Prioridad.PRIORITARIO
    assert NIVEL_A_PRIORIDAD[TriageNivel.IV] == Prioridad.NO_URGENTE
