# Arquitectura y Decisiones de Diseño

## 1. El problema, descompuesto

El enunciado pide un asistente que (a) conversa, (b) clasifica, y (c) genera
un documento estructurado. Son tres responsabilidades con perfiles de riesgo
muy distintos:

- **Conversar** es de bajo riesgo: si el asistente pregunta algo redundante
  o de más, el costo es una molestia menor.
- **Clasificar triage** es de **alto riesgo clínico**: subestimar la
  prioridad de un paciente puede tener consecuencias graves. Esta fase
  necesita el mayor control posible.
- **Generar el resumen** es de riesgo medio: debe ser fiel a lo que el
  paciente reportó, sin inventar ni interpretar de más.

Esta descomposición es la que guio la arquitectura, no una preferencia por
"multiagente porque suena mejor".

## 2. Alternativas consideradas

| Enfoque | Descripción | Por qué se descartó / eligió |
|---|---|---|
| **Single-agent, prompt monolítico** | Un solo prompt maneja conversación + clasificación + resumen en cada llamada. | Descartado: mezcla responsabilidades de riesgo muy distinto en un mismo texto, difícil de testear de forma aislada, y el comportamiento de clasificación se vuelve inconsistente cuando comparte contexto con la lógica conversacional. |
| **Single-agent con máquina de estados** | Un agente, pero el backend cambia el prompt/tools según la fase (recolección → triage → resumen). | Mejor que el anterior, pero sigue siendo "un cerebro" sin aislamiento real entre fases; más difícil de auditar qué prompt exacto generó una clasificación. |
| **Multiagente orquestado (elegido)** | 3 agentes con prompts, tools y contexto propios, coordinados por un grafo (LangGraph). | Separación real de responsabilidades: el agente de triage tiene un prompt corto y estricto, contexto RAG obligatorio, y salida forzada por tool-calling. Esto reduce la superficie de alucinación exactamente en la fase de mayor riesgo. Cada agente se puede testear, mejorar y auditar de forma independiente. |
| **Multiagente + verificador (agente crítico)** | Un segundo agente revisa la clasificación del primero antes de responder. | Es el siguiente nivel de seguridad, ideal para Triage I/II en un entorno real. Se documenta aquí como extensión recomendada pero no se implementó en el prototipo por tiempo — duplicaría latencia y costo sin cambiar el resultado en los 4 casos de prueba del enunciado. |

## 3. Por qué el agente de triage está aislado y "empobrecido" a propósito

El agente de triage:

- Tiene un **prompt corto**, sin instrucciones de tono conversacional ni de
  manejo de charla — solo clasificación.
- **No puede responder con texto libre**: usa `tool_choice` forzado a la
  función `clasificar_triage`, así que su única salida posible es un JSON
  con `triage` restringido al enum `["I","II","III","IV"]`.
- **No puede clasificar "de memoria"**: recibe como contexto obligatorio los
  fragmentos de protocolo recuperados por RAG (Chroma) más relevantes a los
  síntomas reportados, y se le instruye a basar la clasificación
  exclusivamente en ese contexto, siendo conservador ante ambigüedad.

Esto convierte al RAG en un mecanismo de **control**, no solo de
"enriquecimiento de contexto": limita el espacio de justificaciones válidas
del modelo a lo que está documentado.

## 4. Flujo de datos

```
Paciente → POST /chat ──────────────────────────────┐
                                                      ▼
                                    ┌─────────────────────────────┐
                                    │   Agente Recolector          │
                                    │   (conversación, extracción  │
                                    │    de síntomas)               │
                                    └───────────────┬───────────────┘
                                                      │ informacion_completa?
                                          no ─────────┤─────── sí
                                          │                     │
                                   (vuelve al chat)              ▼
                                                    POST /triage
                                                      │
                                    ┌─────────────────────────────┐
                                    │   RAG: Chroma                │
                                    │   busca protocolos relevantes│
                                    └───────────────┬───────────────┘
                                                      ▼
                                    ┌─────────────────────────────┐
                                    │   Agente de Triage            │
                                    │   (tool-calling forzado)      │
                                    └───────────────┬───────────────┘
                                                      ▼
                                                POST /atencion
                                                      │
                                    ┌─────────────────────────────┐
                                    │   Agente de Resumen           │
                                    └───────────────┬───────────────┘
                                                      ▼
                                        Atención médica estructurada
                                        + registro de auditoría (SQLite)
```

El **backend controla el flujo** entre fases (no se delega al LLM decidir
cuándo pasar de recolección a triage) — el LLM solo decide *dentro* de cada
fase.

## 5. Memoria conversacional

Se implementa como estado de sesión en memoria de proceso
(`app/agents/session_state.py`), indexado por `session_id`. Es intencional
mantenerlo simple para el prototipo: la interfaz (`get_session`,
`reset_session`) es la misma que tendría un backend con Redis o el
checkpointer nativo de LangGraph, por lo que migrar a persistencia real en
producción no requiere cambiar la lógica de los agentes.

## 6. RAG: qué se indexó y por qué

`backend/data/protocolos/*.md` contiene 5 protocolos redactados para este
ejercicio, basados en criterios generales tipo ESI (Emergency Severity
Index) adaptados a 4 niveles, cubriendo los síntomas de los casos de prueba
del enunciado (dolor torácico, dificultad respiratoria, fiebre, síntomas
leves de vía respiratoria alta, dolor abdominal). Cada documento se
fragmenta por sección (`##`) e indexa en Chroma con embeddings por defecto.
En un despliegue real, estos documentos deberían ser los protocolos
clínicos oficiales de Emermédica, validados por el equipo médico — el
pipeline de RAG no cambia, solo la fuente de los documentos.

## 7. Próximos pasos (fuera de alcance del prototipo de 2 días)

- Agente verificador para Triage I/II (segunda pasada de validación).
- Observabilidad: tracing de latencia y tokens por agente (ej. vía
  callbacks de LangGraph + un dashboard simple).
- Persistencia de sesión en Redis para soportar múltiples instancias del
  backend.
- Reemplazo de los protocolos de ejemplo por los protocolos clínicos
  oficiales de Emermédica.
