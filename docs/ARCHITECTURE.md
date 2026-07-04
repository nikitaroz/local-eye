# Austin Civic Radar Architecture

## System Overview

Austin Civic Radar is a monorepo with a Next.js web app, FastAPI backend, PostgreSQL database, pgvector embeddings, and native PostgreSQL full-text search. The architecture favors direct application code and small source adapters over large orchestration frameworks.

```text
apps/web  ->  apps/api  ->  PostgreSQL + pgvector + full-text search
                 |
                 +-> Austin Legistar adapter
                 +-> Current-code fixture adapter
                 +-> OpenAI Responses API and embeddings API
```

## Repository Layout

Planned layout:

```text
apps/
  web/
  api/
    app/
      api/
      core/
      db/
      ingestion/
      models/
      rag/
      services/
      schemas/
    alembic/
    tests/

data/
  fixtures/
    legistar/
    current_code/

docs/
  PRODUCT_SPEC.md
  ARCHITECTURE.md
  IMPLEMENTATION_PLAN.md
  DECISIONS.md
  DATA_MODEL.md
  RAG_DESIGN.md

evals/
scripts/
docker-compose.yml
Makefile
.env.example
AGENTS.md
README.md
```

The exact generated framework files may vary, but API, web, fixture, docs, and evaluation boundaries should stay clear.

## Backend

The API uses Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, httpx, pytest, and structured JSON logs.

Primary backend modules:

- `app/core`: settings, logging, request IDs, security helpers, environment handling.
- `app/db`: SQLAlchemy engine, sessions, migrations, PostgreSQL-specific helpers.
- `app/models`: SQLAlchemy ORM models.
- `app/schemas`: Pydantic request and response contracts.
- `app/ingestion`: source adapters, normalizers, chunkers, ingestion orchestration, metrics.
- `app/rag`: retrieval filters, lexical search, vector search, rank fusion, citation validation, generation.
- `app/services`: item, meeting, document, and admin service functions.
- `app/api`: route handlers.

The API is responsible for deterministic legal status, source preservation, retrieval, answer validation, and ingestion idempotency.

## Web

The web app uses Next.js App Router, TypeScript, Tailwind CSS, lightweight accessible components, and Playwright for a minimal browser smoke test.

Initial routes:

- `/`: dashboard with filters, recent items, and upcoming meetings.
- `/items/[id]`: legal item detail with timeline, source links, documents, and meeting references.
- `/ask`: question form, structured answer view, inline citations, and source panel.

The UI must visibly label status and jurisdiction wherever legal or legislative content is displayed. It must include informational-not-legal-advice language in generated answer views.

## Database

PostgreSQL is the only datastore. It stores raw source records, normalized legal items, actions, documents, chunks, meetings, meeting items, embeddings, search vectors, retrieval debug records, and ingestion run metrics. pgvector stores `vector(1536)` embeddings for `text-embedding-3-small` by default.

No Elasticsearch, Qdrant, Redis, Kafka, Celery, Kubernetes, LangChain, or LlamaIndex will be added in the first vertical slice.

## Ingestion Architecture

Ingestion follows a source-adapter pattern:

```text
SourceAdapter.fetch() -> raw source_records -> Normalizer -> Legal item/document/meeting upserts -> Chunker -> Embeddings
```

Adapters are responsible for fetching and source-specific pagination. Normalizers map source records into shared jurisdiction-neutral models. Deterministic status logic lives outside prompts. The chunker creates structure-aware chunks and prevents current-law and proposed-law text from sharing a chunk.

Ingestion must be idempotent by using external IDs, content hashes, source last-modified timestamps when available, and database uniqueness constraints.

Partial upstream failures are normal. Ingestion records metadata and failures instead of silently dropping unavailable attachments or malformed documents.

## AI Integration

The backend uses the OpenAI Responses API for generation and OpenAI embeddings for retrieval vectors. Model names are configurable:

- `OPENAI_GENERATION_MODEL`, default `gpt-5.4-mini`.
- `OPENAI_EMBEDDING_MODEL`, default `text-embedding-3-small`.

When OpenAI is unavailable, `/ask` returns a graceful error with retrieval debug information available in development mode. The system should still allow browsing ingested items and documents.

## Request Flow for `/ask`

1. Create or propagate a request ID.
2. Parse deterministic filters from the question.
3. Run lexical and vector search in PostgreSQL.
4. Fuse rankings and deduplicate chunks.
5. Expand adjacent chunks where useful.
6. Build bounded context of about 8 to 12 chunks.
7. Call the Responses API with a structured output schema.
8. Validate response shape and citation IDs.
9. Reject or repair responses that cite missing context.
10. Store retrieval debug output in development mode.

## Operability

Required operational features:

- JSON structured logs.
- Request IDs on every API request.
- Ingestion run metrics: fetched, upserted, skipped, failed, duration.
- Retrieval timing and selected context logging in development mode.
- Model latency and token usage where returned by the API.
- Health checks for API and database.
- Graceful Legistar and OpenAI failure handling.
- No API keys, full prompts with sensitive data, generated secrets, or unnecessary personal information in logs.

## Security and Local Development

The MVP is local-first. Admin ingestion endpoints use a simple development token configured in `.env`; no user auth is added. Secrets are provided through environment variables only and must not be committed.

## Known Data-Source Risk

The prompt expected `https://webapi.legistar.com/v1/austin`, but smoke testing showed the working client slug appears to be `austintexas`. This must remain configurable and documented. The first Legistar ingestion phase should use saved fixtures before tests assume field shapes; the controlled live phase should save newly observed responses as sanitized fixtures.
