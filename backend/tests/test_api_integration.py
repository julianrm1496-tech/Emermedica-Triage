"""
Tests de integración de los endpoints /chat, /triage y /atencion, mockeando
las llamadas al LLM para que corran sin red ni API key real.
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.db import audit
from app.main import app


@pytest.fixture(autouse=True, scope="module")
def _init_audit_db():
    # El TestClient no dispara automáticamente el evento startup en todas las
    # versiones; garantizamos que la tabla de auditoría exista antes de correr.
    audit.init_db()


client = TestClient(app)


def test_health_check():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_chat_valida_entrada_vacia():
    resp = client.post("/chat", json={"session_id": "s1", "message": ""})
    assert resp.status_code == 422  # error de validación Pydantic


@patch("app.agents.collector_agent.call_with_tool")
def test_chat_flujo_basico(mock_call):
    mock_call.return_value = {
        "respuesta_paciente": "¿Desde cuándo tiene el dolor?",
        "sintomas_extraidos": ["dolor de pecho"],
        "informacion_completa": False,
    }
    resp = client.post("/chat", json={"session_id": "test-session-1", "message": "Me duele el pecho"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["fase"] == "recoleccion"
    assert body["listo_para_triage"] is False


def test_triage_sin_sesion_previa_falla_con_400():
    resp = client.post("/triage", json={"session_id": "sesion-inexistente-xyz"})
    assert resp.status_code == 400
