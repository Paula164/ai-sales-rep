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
- OpenAI API (Responses API): agente con `gpt-6-luna` (elegido frente a gpt-5-mini, ver
  `evals/baselines/`), embeddings con `text-embedding-3-small`; modelos en `app/config.py`
- Postgres 17 + pgvector en Docker; SQLAlchemy 2 + psycopg 3; migraciones con Alembic
- Más adelante: despliegue en la nube, GitHub Actions

## Estructura
- `app/main.py`: aplicación FastAPI y endpoints (`/health`, `/chat`)
- `app/config.py`: ajustes desde `.env` (`OPENAI_API_KEY`, `DATABASE_URL`, modelos)
- `app/db.py`: engine y sesión de SQLAlchemy
- `app/models.py`: tablas (`conversations`, `messages`, `meetings`, `leads`, `doc_chunks`)
- `app/agent/agent.py`: bucle del agente (Responses API + tool calling); recibe la etapa y solo
  ejecuta las herramientas de esa etapa (las demás devuelven un error al modelo).
  `SYSTEM_PROMPT` ya no lo usa el agente: solo `scripts/generate_queries.py` (queries congeladas)
- `app/agent/stages.py`: versión a mano del flujo por etapas: `choose_stage` (etapa según
  historial y `status` del lead), `stage_for_status`, `next_stage` (cambiar de etapa dentro del
  turno solo si la decisión cambia: a `proposal`/`free_tier`, nunca a la misma; si no, `None` =
  fin de turno), `COMMON_PROMPT`, `STAGE_PROMPTS`, `STAGE_TOOLS`
- `app/agent/graph.py`: el mismo flujo con LangGraph (`sales_graph`): `SalesInput`/`SalesState`
  (formulario), `SalesContext` (cliente, modelo, `ToolContext`), un nodo por etapa, `route_start`
  y `route_next`; `main.py` lo ejecuta una vez por turno (`sales_graph.invoke(...)["reply"]`)
- `app/agent/tools.py`: herramientas (`search_docs`, `get_available_slots`, `book_meeting`,
  `qualify_lead`), reglas de cualificación, calendario falso y `SEARCH_RESULTS`
  (constantes al inicio del archivo)
- `app/rag/chunking.py`: trocea las páginas por secciones `##`/`###` (`MAX_CHUNK_CHARS`...)
- `app/rag/store.py`: embeddings (`embed_texts`), guardar fichas (`replace_chunks`) y
  búsqueda híbrida (`search_chunks` → `hybrid_chunks`): significado (`nearest_chunks`, coseno
  en pgvector) + palabras (`keyword_chunks`, texto completo de Postgres), combinadas con RRF (`fuse`)
- `scripts/ingest_docs.py`: trocea, genera embeddings y llena `doc_chunks`
  (`uv run python -m scripts.ingest_docs`; repetir si cambian las docs o el troceado)
- `scripts/eval_retrieval.py` + `evals/retrieval_questions.json`: hit_rate y MRR de la búsqueda;
  columnas = texto (pregunta del lead, query a mano, query de Luna) × método (vector, híbrida)
- `scripts/generate_queries.py`: pide a Luna la query de `search_docs` de cada pregunta y la
  guarda en `evals/luna_queries.json` (congelado en git: Luna no es determinista; regenerar
  solo al cambiar el prompt o la descripción de la herramienta)
- `.vscode/launch.json`: depurador para la API (`API (debug)`) y la evaluación
  (`Eval retrieval (debug)`)
- `scripts/compare_models.py` + `evals/scenarios.json`: mismas conversaciones con varios
  modelos, comprobaciones automáticas; resultados en `evals/results/` (fuera de git) y
  líneas base en `evals/baselines/` (en git)
- `alembic/`: migraciones de la base de datos
- `Dockerfile`, `docker-compose.yml`: servicios `db` (Postgres + pgvector) y `app`
- `scripts/download_docs.py`: descarga las 10 páginas de PostHog (lista `PAGES`) a `data/docs/`
- `data/docs/`: corpus del RAG, en git a propósito (la evaluación necesita un corpus fijo)
- `evals/leads.json`: 30 leads de prueba (perfil, persona y estado esperado)
- `.github/workflows/ci.yml`: CI en cada push (ruff, tests con Postgres + build de la imagen)
- `tests/`: pruebas con pytest
  - `conftest.py`: fixtures (`client` = app con piezas falsas, `db` = sesión para comprobar)
  - `fakes.py`: `FakeOpenAI` (guion de respuestas del modelo: un texto por etapa que atiende) y
    `tool_call(...)`; `tool_results(request=-1)`: resultados de herramientas que viajaron en una
    llamada (el resultado de una herramienta viaja en la llamada siguiente a la que la pidió)
  - `test_qualification.py`, `test_chat.py`, `test_booking.py`, `test_stages.py`, `test_graph.py`, `test_leads_dataset.py`,
    `test_chunking.py`, `test_store.py`, `test_search.py`, `test_hybrid.py`,
    `test_retrieval_metrics.py`

Antes de cada commit (igual que el CI):
`uv run ruff check && uv run ruff format --check && uv run pytest -q`.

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
El calendario y las tareas de cada semana mandan en `PLAN.md` (fuera de git, en `.gitignore`:
tiene datos personales de la búsqueda de empleo; no copiar su contenido a archivos del repo).
Su numeración: Fase 1 = semanas 1-4, Fase 2 = semanas 5-8, Fase 3 = semanas 9-12, extra 13-14.
Aquí abajo, la numeración antigua (1-4) y las notas técnicas de cada etapa.
1. Agente básico con tool calling + API FastAPI + estado en Postgres + Docker
2. RAG: ingesta, chunking, embeddings, pgvector, métricas de recuperación
   - Hecho: ajustar el prompt (leads no cualificados, "no lo sé" sin citas) y
     aprender búsqueda híbrida (embeddings + texto completo de Postgres).
3. Semanas 5-8 (6 h/semana): al terminar, el chat es multiagente, recuerda al lead, agenda con
   aprobación humana y se mide con un conjunto de evaluación.
   - S5 · LangGraph: un nodo por etapa (saludo, cualificación, propuesta) como subagentes;
     cualificación con salida estructurada (presupuesto, urgencia, encaje, puntuación); tests por
     nodo; versión a mano del mismo flujo para comparar. Entregable: el grafo funciona con los
     30 leads. Aprende: estado, nodos y aristas.
   - S6 · Memoria: conversación y lead en Postgres; checkpoints de LangGraph para retomar;
     decidir qué se recuerda y qué se olvida (en el README). Entregable: retoma una
     conversación de ayer. Pendiente de decidir: un lead ya cualificado que abre una conversación
     nueva, ¿va a `greeting` o a `proposal`? (hoy `choose_stage` mira primero el historial vacío).
   - S7 · MCP y aprobación humana: servidor MCP en Python con el calendario simulado; el agente
     lo consume; aprobación humana antes de confirmar. Entregable: cita solo si alguien la aprueba.
   - S8 · Evaluación v1: 30 casos con respuesta esperada; métricas de fundamentación,
     cualificación y uso de herramientas; juez LLM, subconjunto en CI, conversaciones
     sintéticas como regresión con informe antes/después de cambiar un prompt. Entregable: tabla
     con la nota del sistema y qué falla.
4. Evaluación completa y despliegue en la nube
   - Añadir `pyright` (comprobador de tipos, el motor de Pylance) como dependencia de desarrollo y
     un paso en `.github/workflows/ci.yml`: detecta llamadas que no encajan con la firma (como
     `compare_models.py` llamando a `run_agent` sin `stage`, que ruff y los tests no vieron).
     Explicarlo antes de `uv add --dev pyright`; revisar primero los avisos en modo `basic`.
     Avisos de Pylance `basic` (2026-11-25), ninguno falla hoy en ejecución:
     `store.py` `fuse` (`key=scores.get` puede devolver None → usar `scores[item]`);
     `tools.py` `compute_lead_status` (`company_size >= ...` con posible None: el chequeo de
     `missing_lead_fields` no lo ve el comprobador); `compare_models.py` `RecordingClient` no es un
     `OpenAI` (pato que imita al cliente → `Protocol` o ignorar); `agent.py` `tools=`/`input=`
     (diccionarios sueltos frente a los tipos estrictos del SDK, `ToolParam`/`ResponseInputParam`).
   - Antes de terminar el proyecto: repasar qué es LangChain frente a LangGraph con un ejemplo
     concreto (la analogía de piezas frente a vías no quedó clara en la S5).
   - Métricas del juez: **tool calling accuracy** (herramienta y argumentos correctos),
     **qualification accuracy** (datos extraídos), **RAG faithfulness** (responde solo con lo
     que dicen las fichas devueltas, sin inventar funcionalidades), **booking compliance**
     (respeta las reglas de reserva y no promete reuniones ni acciones que no ocurrieron).
   - Comparar de nuevo gpt-5-mini vs gpt-6-luna con estas métricas. gpt-5-mini se retira en
     diciembre de 2026: usar la línea base guardada en `evals/baselines/` (conversaciones y
     resultados de herramientas), que el juez puede puntuar sin volver a llamar al modelo.

Estado actual: fase 1 completa con CI. Fase 2 casi completa: corpus de 10 páginas de
**PostHog** → 112 fichas en pgvector, herramienta `search_docs` funcionando con citas.
Agente migrado a `gpt-6-luna` (gpt-5-mini se retira en diciembre de 2026).
Recuperación medida (`scripts/eval_retrieval.py` + `evals/retrieval_questions.json`, 25 preguntas,
cada una con la pregunta del lead y la query en inglés del agente). Búsqueda híbrida activada:
hit_rate@1=0.84, @3=1.00, MRR=0.92 con queries en inglés (solo embeddings: 0.80 / 0.96 / 0.87).
Con preguntas en español la híbrida empeora: depende de que el agente busque en inglés.
Líneas base en `evals/baselines/2026-11-1*_retrieval*.json`.
Fallo encontrado con el depurador: las queries reales de Luna llevan relleno ("PostHog SSO HIPAA
compliance support") y "posthog" está en 93/112 fichas → Platform Packages cae al 4º puesto y el
agente dice "no lo sé". Añadida esa query a la evaluación (26 preguntas: query/hybrid @3=0.96).
Hecho: filtro de palabras comunes en `keyword_chunks` (`COMMON_WORD_SHARE = 0.5`): mejora quest/hybrid
@3 de 0,88 a 1,00, sin empeorar query/hybrid. Curva de umbrales: meseta entre 0,3 y 0,7 → 0,5 es
robusto; IDF/BM25 aplazado.
Queries reales de Luna medidas (`generate_queries.py`, 2026-11-19): 19 de 25 llevan "PostHog",
más sinónimos y relleno. luna/hybrid @1=0,69, MRR=0,81 (query a mano/hybrid: 0,81 / 0,89);
luna/vector casi no cambia. Causa (breakpoint condicional, pregunta del tech stack): muchas
palabras unidas con OR meten fichas de ruido en la búsqueda por palabras y, con RRF, ganan a la
ficha que era 1ª por significado. El caso del SSO no se repite con la query regenerada.
Probada (A), una descripción más estricta de `query` (sin "PostHog", máx. 7 palabras): descartada,
porque empeora la búsqueda por significado y no mejora la híbrida (el relleno y los sinónimos de
Luna ayudan al embedding; `evals/baselines/2026-11-19_retrieval_query_description.json`).
(B) exigir ≥2 palabras en común: descartada sin programarla (el ruido comparte `use` + otra palabra).
El culpable es `use` (35% de las fichas, pasaba el filtro del 50%). `COMMON_WORD_SHARE` bajado a 0,3:
gana en las 3 tandas de Luna en comparación pareada (luna/hybrid MRR +0,03 a +0,06) y no empeora
las queries a mano (`evals/baselines/2026-11-20_retrieval_common_word_share.json`).
Con las queries de Luna la híbrida no superaba a la de significado sola (tanda 3: MRR 0,79 frente
a 0,87). Hecho (C): RRF con pesos (`WORDS_WEIGHT`), barrido 0/0,25/0,5/0,75/1 en 3 tandas
congeladas (0 = comprobación de cordura, sale igual que vector). Elegido `WORDS_WEIGHT = 0.25`:
empata con vector en luna2/luna3, −0,03 en luna1 (1-2 preguntas; una pregunta del 1º al 2º = 0,02 de
MRR) y +0,06 a +0,10 con textos limpios (quest/hybrid 0,94, query/hybrid 0,90)
(`evals/baselines/2026-11-22_retrieval_words_weight.json`). Fallos que no arregla la búsqueda por palabras: a Luna le falta el sinónimo clave
(SSO sin "single sign-on") o añade palabras de otro tema (estimar coste + "sessions replay").
Idea aparte: varios trozos de la misma sección larga ocupan huecos del top.
Prompt ajustado: a leads no cualificados no se les muestran horarios (`_meeting_refusal` en
código + prompt) y se sugiere el plan gratuito; "no lo sé" sin citas.
Semana 5 (LangGraph) en curso; el código lo escribo yo y Claude guía. Paso 0 hecho (recorrido de
una petición, sesión/commit, el modelo no recuerda). Hecha la versión a mano por etapas
(greeting, qualification, proposal, free_tier): `main.py` elige la etapa una vez por turno con
`choose_stage`; las herramientas de cada etapa se aplican en código, no solo en la lista que ve el
modelo (la lista es la carta, `run_agent` es la cocina). Dos barreras: etapa (qué herramientas
existen) y `_meeting_refusal` (regla de negocio con el `status` actual, p. ej. lead descalificado a
mitad de turno en proposal). El límite de la versión a mano (la etapa no cambiaba dentro del turno)
lo resuelve el grafo. Cada barrera tiene su test en `test_booking.py`: el orden de la cinta decide
cuál se prueba (descalificar y reservar en la misma etapa → `_meeting_refusal`).
Hecho: `compare_models.py` pasa la etapa y solo captura `(OpenAIError, RuntimeError)` (antes un
`except` amplio guardaba "ERROR: TypeError" como respuesta); LangGraph instalado; `next_stage`
con test parametrizado. Hecho `graph.py` (`sales_graph`): entrada `SalesInput` (mensajes + status,
`input_schema`) y estado `SalesState` (+ `stage`, `reply`; se guardará en S6) frente a contexto
(`SalesContext` vía `context_schema`: cliente, modelo y `ToolContext`, no serializable); un nodo
por etapa (`run_stage` lee el lead después de `run_agent`); `route_start` (`choose_stage` con
`messages[:-1]`) y `route_next` (`next_stage` o `END`), con lista exacta de destinos por nodo
(dibujo + barrera). Una sola respuesta visible por turno: la de la última etapa. El cambio de etapa
dentro del turno ya funciona (`tests/test_graph.py`, 4 recorridos). Comprobado con `uvx pyright`
(0 errores en `graph.py` y su test). `main.py` ya usa `sales_graph`; las cintas de
`test_booking.py` se ajustaron (un texto por etapa). Siguiente: probarlo con los 30 leads
(entregable S5).
Para el juez (S8): comprobar que las queries de
`search_docs` están en inglés; el agente llama a `qualify_lead` en cada turno
aunque no haya datos nuevos y repite `search_docs` con la misma pregunta. Las queries de Luna
varían mucho entre tandas (con el mismo prompt, luna/hybrid MRR entre 0,68 y 0,85): medir la
recuperación con las queries reales de cada conversación y con varias tandas, nunca con una sola;
para comparar dos cambios, usar comparación pareada (mismas queries, los dos cambios).

## Cómo trabajar conmigo
- Soy AI engineer (ML clásico y datos) pero nueva en FastAPI, RAG, Docker, cloud y agentes.
- Quiero entender cada pieza: explica qué hace cada archivo y cada línea y por qué existe.
- Avanza paso a paso, un archivo cada vez, sin pegar bloques grandes de código sin explicar.
- Responde en español; el código y los nombres en inglés.

## Reglas
- Nunca leas, imprimas ni subas `.env` ni la clave de OpenAI.
- No añadas dependencias sin explicar para qué sirven.
- Commits y PRs sin atribución a Claude (ni `Co-Authored-By` ni "Generated with Claude Code"):
  el uso de Claude Code como tutor y asistente se explica una sola vez en el README.