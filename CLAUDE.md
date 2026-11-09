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
- OpenAI API, modelo `gpt-5-mini` (agente y juez configurables en `app/config.py`)
- Más adelante: Postgres con pgvector, Docker, despliegue en la nube, GitHub Actions

## Estructura
- `app/main.py`: aplicación FastAPI y endpoints (`/health`, `/chat`)
- `app/config.py`: ajustes desde `.env` (`OPENAI_API_KEY`, `DATABASE_URL`, modelos)
- `app/db.py`: engine y sesión de SQLAlchemy
- `app/models.py`: tablas (`conversations`, `messages`, `meetings`)
- `app/agent/agent.py`: bucle del agente (Responses API + tool calling)
- `app/agent/tools.py`: herramientas (`get_available_slots`, `book_meeting`)
- `Dockerfile`, `docker-compose.yml`: servicios `db` (Postgres + pgvector) y `app`
- `tests/`: pruebas (vacío por ahora)

Tablas creadas a mano con `Base.metadata.create_all` (sin migraciones todavía).
Desarrollo diario: `docker compose up -d db` + `uv run uvicorn app.main:app --reload`.

## Plan por fases
1. Agente básico con tool calling + API FastAPI + estado en Postgres + Docker
2. RAG: ingesta, chunking, embeddings, pgvector, métricas de recuperación
3. Orquestación multiagente (cualificación, pitch), comparando LangGraph con hacerlo a mano
4. Evaluación (LLM-as-judge, tests de regresión) y despliegue en la nube

Estado actual: fase 1 casi completa. Agente con memoria en Postgres, tool calling para
agendar reuniones (calendario falso) y todo dockerizado. Falta: `cualificar_lead` (tabla
de leads; buen momento para introducir Alembic). `buscar_info` se pospone a la fase 2 (RAG).

## Cómo trabajar conmigo
- Soy AI engineer (ML clásico y datos) pero nueva en FastAPI, RAG, Docker, cloud y agentes.
- Quiero entender cada pieza: explica qué hace cada archivo y cada línea y por qué existe.
- Avanza paso a paso, un archivo cada vez, sin pegar bloques grandes de código sin explicar.
- Responde en español; el código y los nombres en inglés.

## Reglas
- Nunca leas, imprimas ni subas `.env` ni la clave de OpenAI.
- No añadas dependencias sin explicar para qué sirven.