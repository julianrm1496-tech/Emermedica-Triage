# Emermédica: Asistente Inteligente de Triage

Este es un prototipo de auxiliar de enfermería digital para Emermédica. Recibe los síntomas del paciente, hace preguntas de seguimiento cuando falta información, clasifica el nivel de triage (I a IV) y arma una atención médica estructurada al final. Es importante aclarar que el sistema no emite diagnósticos médicos en ningún momento, solo clasifica prioridad y apoya la toma de decisiones del personal de salud.

## Cómo está pensada la arquitectura

Decidí construirlo como un sistema multiagente en vez de un solo prompt gigante. La razón es que el proyecto tiene tres tareas con niveles de riesgo muy distintos: conversar con el paciente es de bajo riesgo, clasificar el triage es de alto riesgo clínico, y redactar el resumen es de riesgo medio. Mezclar todo eso en un solo prompt hace que sea difícil de testear y que el comportamiento se vuelva inconsistente.

Por eso separé el trabajo en tres agentes:

1. Un agente recolector, que conversa con el paciente y decide cuándo ya tiene suficiente información para pasar a clasificación.
2. Un agente de triage, que es el más delicado del sistema. Usa RAG para consultar protocolos clínicos documentados y responde siempre en un formato forzado (tool calling), nunca con texto libre.
3. Un agente de resumen, que redacta la atención médica final a partir de la conversación completa.

La orquestación entre estos tres agentes la escribí en Python puro (no usé ningún framework externo tipo LangGraph), con un módulo que decide en qué momento le toca hablar a cada agente. Todo el detalle de esta decisión, junto con las otras arquitecturas que consideré y descarté, está documentado en [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md).

## Estructura del repositorio

```
/backend    → FastAPI, orquestación de agentes, Chroma para el RAG, SQLite para auditoría
/frontend   → React + Vite, con el chat y la tarjeta de resultado de triage
/docs       → Arquitectura, decisiones de diseño, colección Postman
```

## Cómo levantarlo

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
# En Windows PowerShell sería: py -m venv .venv, y luego .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
```

Después de copiar el `.env`, ábrelo y pon tu API key de Google (se genera gratis en aistudio.google.com, sin necesidad de tarjeta de crédito). Luego:

```bash
uvicorn app.main:app --reload --port 8000
```

La API queda corriendo en `http://localhost:8000`. FastAPI genera automáticamente documentación interactiva en `http://localhost:8000/docs`, útil para probar los endpoints sin necesitar el frontend.

### Tests

```bash
cd backend
pytest -v
```

Los tests mockean las llamadas al modelo, así que no gastan cuota de API ni necesitan una key configurada. Cubren, entre otras cosas, los cuatro casos de prueba que venían en el enunciado de la prueba técnica.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Va a quedar disponible en `http://localhost:5173`. El archivo `.env` del frontend ya apunta por defecto a `http://localhost:8000`, así que normalmente no hay que tocarlo si el backend está corriendo en el puerto de siempre.

Un detalle: el logo institucional tiene que estar guardado en `frontend/public/emermedica-logo.png` para que el header se vea bien.

## Endpoints

| Método | Ruta | Qué hace |
|--------|------|----------|
| POST | `/chat` | Recibe un mensaje del paciente y devuelve la siguiente pregunta, o confirma que ya hay información suficiente para clasificar. |
| POST | `/triage` | Clasifica el nivel de triage con base en los síntomas recolectados hasta ese punto de la sesión. |
| POST | `/atencion` | Genera la atención médica estructurada completa (triage más resumen clínico) y la guarda en el registro de auditoría. |

Los ejemplos completos de request y response están en la colección de Postman, en [`docs/Emermedica_Triage.postman_collection.json`](docs/Emermedica_Triage.postman_collection.json).

## Seguridad

Traté de cubrir los puntos que pedía el enunciado de esta forma:

- Las credenciales nunca están escritas en el código. Se leen desde variables de entorno, cargadas desde un archivo `.env` que está en `.gitignore` y por lo tanto nunca se sube al repositorio.
- Todas las entradas pasan por validación con Pydantic antes de tocar cualquier lógica de negocio: longitudes mínimas y máximas, tipos correctos, y un saneo básico de caracteres raros en los mensajes.
- El manejo de errores está separado en capas: si falla algo del lado del cliente devuelve 400, si falla la comunicación con el modelo devuelve 502, y cualquier otro error inesperado devuelve 500 sin exponer el detalle interno real al usuario final (ese detalle solo queda en el log del servidor).
- Cada llamada a los tres endpoints queda registrada en una base SQLite (`backend/audit.db`), con fecha, sesión, y si tuvo éxito o no.
- La tabla de auditoría de eventos no guarda el contenido de la conversación del paciente, solo guarda información técnica del evento. El único lugar donde queda algo del contenido clínico es en la tabla de atenciones, y ahí solo se guarda el resumen ya redactado, no la transcripción completa.

## Problemas que me encontré armando esto

Vale la pena dejarlos documentados porque son reales y alguien más podría toparse con lo mismo.

Si al instalar aparece un conflicto de dependencias entre pydantic y httpx, es porque el SDK de Google necesita versiones más recientes de esas dos librerías que las que usan otros paquetes del proyecto por defecto. Las versiones que dejé en `requirements.txt` ya están alineadas para que no pase esto.

Si el backend dice que la API key no está configurada aunque el `.env` sí existe, revisa que hayas reiniciado el servidor después de crearlo o editarlo. El `--reload` de uvicorn recarga el código automáticamente, pero no vuelve a leer el `.env`.

Si sale un error de modelo no encontrado o descontinuado, es porque Google actualiza sus modelos seguido. Por eso dejé configurado el alias `gemini-flash-latest` en vez de fijar una versión exacta, así el proyecto no se rompe cada vez que sacan un modelo nuevo.

Si sale un error 429 de cuota excedida, es el límite del free tier de Gemini, que es por minuto. Se soluciona solo esperando un poco.

Y si editas los protocolos de triage (los archivos `.md` en `backend/data/protocolos/`) y no ves el cambio reflejado, es porque el RAG solo indexa la primera vez que la base de datos vectorial está vacía. Hay que borrar la carpeta `backend/data/chroma_db/` para forzar que se vuelva a indexar todo.

## Qué le falta a esto para ser un sistema real

Esto es un prototipo hecho en un par de días, no un producto terminado. Los protocolos de triage que usé los escribí yo basándome en criterios generales tipo ESI, no son los protocolos oficiales de Emermédica, así que en un entorno real habría que reemplazarlos por los que valide el equipo médico de la institución. La memoria de la conversación vive en memoria RAM del servidor mientras corre, así que se pierde si se reinicia, y no está pensada para manejar datos clínicos reales de forma segura a largo plazo. Y para casos de alto riesgo (triage I y II) sería buena idea agregar un segundo agente que verifique la clasificación antes de confirmarla, como una capa extra de seguridad.
