"""
Registro básico de auditoría en SQLite (requisito de seguridad del PDF).
Guarda cada atención generada con timestamp, sesión, y resultado —
sin almacenar el texto libre completo de la conversación en la tabla de
auditoría principal, para minimizar exposición de datos sensibles.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "audit.db")


@contextmanager
def _conn():
    connection = sqlite3.connect(DB_PATH)
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS atenciones (
                id_atencion TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                fecha_utc TEXT NOT NULL,
                triage TEXT NOT NULL,
                prioridad TEXT NOT NULL,
                especialidad_sugerida TEXT NOT NULL,
                resumen_clinico TEXT NOT NULL,
                num_sintomas INTEGER NOT NULL,
                modelo TEXT NOT NULL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS eventos_auditoria (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_utc TEXT NOT NULL,
                session_id TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                exito INTEGER NOT NULL,
                detalle TEXT
            )
            """
        )


def registrar_atencion(session_id: str, resultado_triage: Dict[str, Any], resumen: str, num_sintomas: int, modelo: str) -> str:
    id_atencion = str(uuid.uuid4())
    with _conn() as c:
        c.execute(
            """
            INSERT INTO atenciones
            (id_atencion, session_id, fecha_utc, triage, prioridad, especialidad_sugerida, resumen_clinico, num_sintomas, modelo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                id_atencion,
                session_id,
                datetime.now(timezone.utc).isoformat(),
                resultado_triage["triage"],
                resultado_triage["prioridad"],
                resultado_triage["especialidadSugerida"],
                resumen,
                num_sintomas,
                modelo,
            ),
        )
    return id_atencion


def registrar_evento(session_id: str, endpoint: str, exito: bool, detalle: str = "") -> None:
    with _conn() as c:
        c.execute(
            """
            INSERT INTO eventos_auditoria (fecha_utc, session_id, endpoint, exito, detalle)
            VALUES (?, ?, ?, ?, ?)
            """,
            (datetime.now(timezone.utc).isoformat(), session_id, endpoint, int(exito), detalle[:500]),
        )
