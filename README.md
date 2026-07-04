# Austin Civic Radar

Austin Civic Radar is a local-first civic-law intelligence application for Austin housing, zoning, residential development, short-term-rental, and property-related city activity.

This product provides civic information, not legal advice. Primary government sources are authoritative; generated summaries are secondary and must cite source records or document chunks.

## Current Status

The first product slices are in place:

- FastAPI app with `GET /health`.
- Request ID middleware and structured logging setup.
- Alembic baseline wiring.
- Docker Compose PostgreSQL with pgvector.
- Curated current-code ingestion and browsing.
- Legistar ingestion for Austin zoning/property matters, attachment metadata, and meeting agenda items.
- Controlled live Legistar ingestion that fetches a bounded, sanitized sample from the Legistar API and loads it directly into PostgreSQL; a saved sample JSON can still be refreshed for offline demos and tests.
- PostgreSQL full-text plus pgvector retrieval smoke path with development debug output.
- Local `/ask` endpoint that retrieves source chunks from PostgreSQL, uses Ollama when configured, validates citation IDs, and falls back to an extractive answer if the local model is unavailable.
- Fast `/personalized-summary` endpoint for preference-based recent-development digests without running full RAG search.
- Next.js dashboard sections for current law, Legistar matters, and meeting activity.
- Dashboard personal radar controls for audience, topics, status, and lookback window.
- Next.js Ask screen for recent-law questions with citation and status panels.
- Documented Makefile commands for the current MVP workflow.

## Prerequisites

- Docker.
- Python 3.12 or a current compatible Python.
- `uv` for Python dependency management.
- `mise` for installing and running the repository-pinned Node.js/npm toolchain.
- Optional: Ollama for local answer generation.

Node.js is pinned in `.mise.toml`; web commands run through `mise exec -- npm ...`.

## Setup

```bash
cp .env.example .env
make deps-up
make api-install
make web-install
make web-install-browsers
make api-migrate
```

## Run Locally

Start the API:

```bash
make api-dev
```

Start the web app in another terminal:

```bash
make web-dev
```

Then open `http://127.0.0.1:3000`. The dashboard includes a Personal Radar digest that is faster than open-ended Ask because it summarizes recent matching records directly. The Ask screen is available at `http://127.0.0.1:3000/ask`.

## Local LLM

The MVP can use a local Ollama model for answer drafting after Postgres retrieval.

Install and start Ollama, then pull the default model:

```bash
brew install ollama
ollama serve
ollama pull qwen2.5:7b
```

For a faster dashboard demo, pull a smaller model and set it as the digest model:

```bash
ollama pull qwen2.5:3b
```

Then set `OLLAMA_DIGEST_MODEL=qwen2.5:3b` in `.env`. Open-ended Ask can still use
`OLLAMA_GENERATION_MODEL=qwen2.5:7b`, while the dashboard briefing uses the faster model.
For a faster live demo, you can also set `OLLAMA_ASK_MODEL=qwen2.5:3b`. Ask will use fewer
source chunks by default through `ASK_CONTEXT_CHUNKS=6` and still validates citations.

Smoke-test Ollama directly:

```bash
curl http://127.0.0.1:11434/api/generate \
  -d '{"model":"qwen2.5:7b","prompt":"Say hello from Austin Civic Radar.","stream":false}'
```

`AI_PROVIDER=ollama` is the default in `.env.example`. If Ollama is not running, `/ask` returns a conservative extractive fallback using retrieved chunks only.

## Validation Commands

Starting dependencies:

```bash
make deps-up
```

Applying migrations:

```bash
make api-migrate
```

Resetting local migrations during development:

```bash
make api-migrate-reset
```

Running API tests:

```bash
make api-test
```

To run a specific API test file:

```bash
make api-test PYTEST_ARGS=tests/test_health.py
```

Running web tests:

```bash
make web-install-browsers
make web-test
```

Running lint and formatting checks:

```bash
make lint
make format-check
```

Running type checks:

```bash
make typecheck
```

Running the end-to-end smoke test:

```bash
make smoke
```

Running retrieval smoke:

```bash
make retrieval-smoke
```

Running Ask smoke with the local model:

```bash
make ask-smoke
make ask-smoke ASK_QUESTION="What zoning matters is Austin considering?"
```

The command prints a `request_id`. In development, inspect the saved retrieval trace at:

```text
http://127.0.0.1:8000/debug/retrieval/{request_id}
```

Ingesting saved local data:

```bash
make ingest-current-code
make ingest-legistar-samples
```

`make ingest-current-code` ingests the curated current-law corpus.
`make ingest-legistar-samples` ingests every saved Austin Legistar sample in `data/fixtures/legistar`.

Ingesting a controlled live Legistar sample:

```bash
make legistar-smoke
make ingest-legistar-live
```

`make ingest-legistar-live` fetches a bounded recent sample from Austin Legistar and ingests it directly into PostgreSQL (no intermediate file). Defaults scan 300 recent matters and 25 recent events, prefer housing/zoning/property/development matches, load at least 75 matters when available, and cap at 125 matters. To refresh the saved offline sample JSON instead, run `make save-legistar-sample`.

For a larger or smaller demo corpus:

```bash
make ingest-legistar-live RECENT_MATTER_LIMIT=500 EVENT_LIMIT=40 MIN_MATTERS=100 MAX_MATTERS=175
```

Extracting text from already-ingested Legistar attachments:

```bash
make extract-attachments ATTACHMENT_LIMIT=80 ATTACHMENT_MAX_MB=20
```

The extractor downloads official attachment URLs already stored in the database, skips oversized
files, marks parse failures, and creates searchable chunks for PDFs and Word documents. Re-run it
to continue through remaining metadata-only attachments.

The configured default Legistar base is `https://webapi.legistar.com/v1/austintexas`, based on the initial smoke test documented in `docs/PRODUCT_SPEC.md` and `docs/DECISIONS.md`.

## Environment

Copy `.env.example` to `.env`. Do not commit credentials or generated secrets.

Important settings:

- `DATABASE_URL`: PostgreSQL connection string.
- `ADMIN_TOKEN`: development-only token for future ingestion endpoints.
- `LEGISTAR_BASE_URL`: configurable Austin Legistar base URL.
- `AI_PROVIDER`: defaults to `ollama`; non-Ollama values use the extractive fallback for now.
- `OLLAMA_BASE_URL`: local Ollama URL, default `http://127.0.0.1:11434`.
- `OLLAMA_GENERATION_MODEL`: local generation model, default `qwen2.5:7b`.
- `OLLAMA_DIGEST_MODEL`: optional faster model for dashboard briefings, for example `qwen2.5:3b`.
- `OLLAMA_ASK_MODEL`: optional faster model for Ask, for example `qwen2.5:3b`.
- `ASK_CONTEXT_CHUNKS`: number of retrieved source chunks sent to Ask generation, default `6`.
- `OPENAI_API_KEY`: reserved for a later OpenAI Responses provider.
- `OPENAI_GENERATION_MODEL`: default `gpt-5.4-mini`.
- `OPENAI_EMBEDDING_MODEL`: default `text-embedding-3-small`.
- `NEXT_PUBLIC_API_BASE_URL`: API URL used by the web app.

## Documentation

- `docs/PRODUCT_SPEC.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/RAG_DESIGN.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/DECISIONS.md`
