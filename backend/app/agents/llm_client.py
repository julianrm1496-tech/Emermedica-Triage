"""
Wrapper delgado sobre el SDK de Google Gemini (google-genai). Centraliza el
manejo de errores y la lectura de la API key desde variable de entorno
(nunca hardcodeada), cumpliendo el requisito de seguridad del PDF.

Este es el ÚNICO archivo del proyecto que conoce el proveedor de LLM
concreto (Gemini). El resto de agentes le habla a este módulo, no
directamente al SDK — por eso cambiar de proveedor (ej. volver a Claude o
usar OpenAI) solo implica reescribir este archivo.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from google import genai
from google.genai import types
from google.genai.errors import APIError

MODEL_NAME = os.getenv("GOOGLE_MODEL", "gemini-flash-latest")

# Reintentos si el modelo, a pesar del modo forzado, no devuelve una
# function call válida (Gemini es un poco menos estricto que Claude en esto).
MAX_REINTENTOS_TOOL = 2


class LLMClientError(Exception):
    """Error controlado al invocar el LLM, para manejo explícito en la API."""


def _get_client() -> genai.Client:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise LLMClientError(
            "GOOGLE_API_KEY no está configurada. Defínela como variable de "
            "entorno (ver .env.example)."
        )
    return genai.Client(api_key=api_key)


def _historial_a_contents(messages: List[Dict[str, Any]]) -> List[types.Content]:
    """Convierte el historial estilo [{role, content}, ...] al formato de
    Gemini, donde el rol del asistente se llama 'model' en vez de 'assistant'."""
    contents = []
    for m in messages:
        role = "model" if m["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))
    return contents


def call_with_tool(
    system_prompt: str,
    messages: List[Dict[str, Any]],
    tool_schema: Dict[str, Any],
    max_tokens: int = 1024,
) -> Dict[str, Any]:
    """
    Llama al modelo forzando el uso de una función específica (tool_config
    mode='ANY'), de modo que la respuesta SIEMPRE sea el JSON estructurado
    definido por tool_schema, nunca texto libre. Esto es lo que blinda al
    agente de triage contra respuestas ambiguas o no parseables.

    Gemini es un poco menos estricto que Claude siguiendo el modo forzado en
    casos raros, así que reintentamos si no llega function_call.
    """
    client = _get_client()

    function_decl = types.FunctionDeclaration(
        name=tool_schema["name"],
        description=tool_schema.get("description", ""),
        parameters_json_schema=tool_schema["input_schema"],
    )
    tools = [types.Tool(function_declarations=[function_decl])]

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        max_output_tokens=max_tokens,
        tools=tools,
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode="ANY",
                allowed_function_names=[tool_schema["name"]],
            )
        ),
    )

    ultimo_error = None
    for intento in range(MAX_REINTENTOS_TOOL + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=_historial_a_contents(messages),
                config=config,
            )
        except APIError as e:
            raise LLMClientError(f"Error al llamar al modelo: {e}") from e

        if response.function_calls:
            call = response.function_calls[0]
            return dict(call.args)

        ultimo_error = "El modelo respondió sin llamar a la función esperada."

    raise LLMClientError(
        f"El modelo no devolvió una respuesta de herramienta válida tras "
        f"{MAX_REINTENTOS_TOOL + 1} intentos. Último detalle: {ultimo_error}"
    )


def call_text(
    system_prompt: str,
    messages: List[Dict[str, Any]],
    max_tokens: int = 512,
) -> str:
    """Llamada normal de texto libre, usada solo por el agente conversacional
    (recolección de síntomas), donde SÍ queremos lenguaje natural."""
    client = _get_client()
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        max_output_tokens=max_tokens,
    )
    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=_historial_a_contents(messages),
            config=config,
        )
    except APIError as e:
        raise LLMClientError(f"Error al llamar al modelo: {e}") from e

    return (response.text or "").strip()
