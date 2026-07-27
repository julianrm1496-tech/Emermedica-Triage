"""
Manejo de estado por sesión de conversación (memoria conversacional).

Para el prototipo usamos un store en memoria de proceso, simple y suficiente
para la prueba técnica. En producción esto se reemplazaría por Redis o el
checkpointer nativo de LangGraph con backend persistente, sin cambiar la
interfaz de estas funciones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class SessionState:
    historial: List[Dict[str, str]] = field(default_factory=list)
    sintomas: List[str] = field(default_factory=list)
    listo_para_triage: bool = False
    triage_resultado: dict | None = None
    resumen_clinico: str | None = None


_SESSIONS: Dict[str, SessionState] = {}


def get_session(session_id: str) -> SessionState:
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = SessionState()
    return _SESSIONS[session_id]


def reset_session(session_id: str) -> None:
    _SESSIONS[session_id] = SessionState()
