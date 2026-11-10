# AI Sales Rep

## Objetivo
Proyecto personal de portfolio: un mini comercial de IA para ventas inbound.
Atiende a leads por chat, responde con RAG sobre la documentación de un producto
real (PostHog o Supabase), cualifica al lead, agenda una reunión y guarda todo en
un CRM. Un agente evaluador puntúa cada conversación. Motivación: demostrar el
stack de startups de agentes de ventas con IA (agentes, RAG, evaluación, backend
de producción).

## Stack
- Python 3.12, gestionado con uv (`uv add`, `uv run`, `uv sync`; no pip)
- FastAPI + uvicorn
- pydantic-settings para la configuración (lee `.env`)
- OpenAI API (Responses API), modelo `gpt-5-mini` (agente y juez configurables en `app/config.py`)
- Postgres 17 + pgvector en Docker; SQLAlchemy 2 + psycopg 3; migraciones con Alembic
- Más adelante: despliegue en la nube, GitHub Actions

## Estructura
- `app/main.py`: aplicación FastAPI y endpoints (`/health`, `/chat`)
- `app/config.py`: ajustes desde `.env` (`OPENAI_API_KEY`, `DATABASE_URL`, modelos)
- `app/db.py`: engine y sesión de SQLAlchemy
- `app/models.py`: tablas (`conversations`, `messages`, `meetings`, `leads`)
- `app/agent/agent.py`: bucle del agente (Responses API + tool calling) y system prompt
- `app/agent/tools.py`: herramientas (`get_available_slots`, `book_meeting`, `qualify_lead`),
  reglas de cualificación y calendario falso (constantes al inicio del archivo)
- `alembic/`: migraciones de la base de datos
- `Dockerfile`, `docker-compose.yml`: servicios `db` (Postgres + pgvector) y `app`
- `scripts/download_docs.py`: descarga las 10 páginas de PostHog (lista `PAGES`) a `data/docs/`
- `data/docs/`: corpus del RAG, en git a propósito (la evaluación necesita un corpus fijo)
- `evals/leads.json`: 30 leads de prueba (perfil, persona y estado esperado)
- `.github/workflows/ci.yml`: CI en cada push (tests con Postgres + build de la imagen)
- `tests/`: pruebas con pytest
  - `conftest.py`: fixtures (`client` = app con piezas falsas, `db` = sesión para comprobar)
  - `fakes.py`: `FakeOpenAI` (guion de respuestas del modelo) y `tool_call(...)`
  - `test_qualification.py`, `test_chat.py`, `test_booking.py`

Tests: `docker compose up -d db` + `uv run pytest -v`. Usan la base de datos `sales_test`
(tu `DATABASE_URL` con el nombre cambiado, o `TEST_DATABASE_URL` si existe); se niegan a
ejecutarse contra una base que no acabe en `_test`. Solo el modelo es falso: las herramientas
y la base de datos son reales. En tests sí se usa `create_all` (la base se recrea en cada ejecución).

Principio de diseño: el modelo extrae datos; las reglas de negocio las aplica el código
(cualificación, solo leads cualificados reservan, validación de email y huecos).

Migraciones: cambiar `models.py` → `uv run alembic revision --autogenerate -m "..."` →
revisar el archivo generado → `uv run alembic upgrade head`. No usar `create_all`.
Desarrollo diario: `docker compose up -d db` + `uv run uvicorn app.main:app --reload`
(con el contenedor `app` parado, o ambos ocuparán el puerto 8000).

## Plan por fases
1. Agente básico con tool calling + API FastAPI + estado en Postgres + Docker
2. RAG: ingesta, chunking, embeddings, pgvector, métricas de recuperación
3. Orquestación multiagente (cualificación, pitch), comparando LangGraph con hacerlo a mano
4. Evaluación (LLM-as-judge, tests de regresión) y despliegue en la nube

Estado actual: fase 1 completa, con tests (17). Producto elegido: **PostHog**
(docs en el repo `PostHog/posthog.com`, carpeta `contents/docs/`, licencia MIT; también
`posthog.com/llms.txt` y páginas en `.md`). Siguiente: fase 2 (RAG), con la herramienta
`buscar_info`. Pendiente: ajustar prompt/reglas de cualificación a PostHog (p. ej. sugerir
el plan gratuito a leads no cualificados).

## Cómo trabajar conmigo
- Soy AI engineer (ML clásico y datos) pero nueva en FastAPI, RAG, Docker, cloud y agentes.
- Quiero entender cada pieza: explica qué hace cada archivo y cada línea y por qué existe.
- Avanza paso a paso, un archivo cada vez, sin pegar bloques grandes de código sin explicar.
- Responde en español; el código y los nombres en inglés.

## Reglas
- Nunca leas, imprimas ni subas `.env` ni la clave de OpenAI.
- No añadas dependencias sin explicar para qué sirven.