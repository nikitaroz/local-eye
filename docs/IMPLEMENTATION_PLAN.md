# Austin Civic Radar Implementation Plan

## Working Rules

- Complete one vertical slice before secondary features.
- Keep changes narrowly scoped and verifiable.
- Add or update tests for every behavior change.
- Record material decisions in `docs/DECISIONS.md`.
- Update `README.md` and `.env.example` whenever setup changes.
- Use saved fixtures for automated external-source tests.
- Do not claim a command passed unless it was run.

## Risks and Unknowns

- The expected Legistar client slug `austin` did not work during smoke testing; `austintexas` returned a valid Matter. The base URL must be configurable and live ingestion must start with a controlled smoke command.
- Legistar endpoint shapes for histories, attachments, versions, code sections, events, event items, votes, and roll calls still need representative samples.
- Effective-date information may not be consistently exposed by Legistar fields and may require attachment text or curated interpretation. The system must use `passed_not_effective` or `unknown` rather than guessing.
- Attachment extraction quality depends on attachment formats. The MVP should preserve metadata and extraction failures.
- OpenAI credentials may be unavailable in local development. Fixture ingestion, browsing, and retrieval tests must still run without them.
- pgvector setup differs across local machines. Docker Compose should pin a Postgres image that includes pgvector.

## Phase 0: Planning Documents

Status: complete when this document set has been reviewed and no application code has been added.

Scope:

- Create product, architecture, data model, RAG, implementation plan, and decisions docs.
- Record initial Legistar smoke-test findings.
- Do not implement application code yet.

Validation commands:

```bash
rg --files docs
sed -n '1,220p' docs/PRODUCT_SPEC.md
sed -n '1,260p' docs/ARCHITECTURE.md
sed -n '1,320p' docs/DATA_MODEL.md
sed -n '1,260p' docs/RAG_DESIGN.md
sed -n '1,320p' docs/IMPLEMENTATION_PLAN.md
sed -n '1,220p' docs/DECISIONS.md
```

Completion criteria:

- All six docs exist.
- Docs agree on source slug configurability, MVP scope, status rules, storage, retrieval, and phase ordering.
- Implementation has not started.

## Phase 1: Monorepo Skeleton and Local Infrastructure

Thin vertical slice begins here.

Scope:

- Initialize monorepo directories.
- Add FastAPI app skeleton with `GET /health`.
- Add Next.js app skeleton with dashboard placeholder wired to API health.
- Add Docker Compose for PostgreSQL with pgvector.
- Add Alembic baseline setup.
- Add Makefile commands for documented local workflow.
- Add `.env.example` and README setup instructions.

Validation commands:

```bash
make deps-up
make api-migrate
make api-test
make web-test
make lint
make typecheck
make smoke
```

Completion criteria:

- API health confirms app and database connectivity.
- Web app loads locally and can display API health.
- README documents dependency startup, migrations, tests, lint, type checks, smoke test, fixture ingestion command placeholder, and live Legistar command placeholder.
- No business behavior beyond health and skeleton UI.

## Phase 2: Database Schema and Deterministic Core

Scope:

- Implement SQLAlchemy models and Alembic migration for the core tables in `DATA_MODEL.md`.
- Implement content hashing for canonical JSON and text.
- Implement deterministic status determination for current fixtures and Legistar matter fields.
- Implement source record, legal item, action, document, chunk, meeting, and meeting item upsert helpers.

Validation commands:

```bash
make api-format
make api-lint
make api-typecheck
make api-test tests/test_content_hashing.py tests/test_status_determination.py tests/test_idempotent_upserts.py
make api-migrate-reset
```

Completion criteria:

- Migrations create pgvector extension and all core tables.
- Unit tests cover content hashing, status determination, and idempotent upserts.
- Re-running the same upsert inputs does not create duplicates.

## Phase 3: Fixture-Backed Current-Code Vertical Slice

Scope:

- Add a small curated `data/fixtures/current_code/` corpus.
- Implement `POST /admin/ingest/current-code-fixtures` and equivalent CLI or Makefile command.
- Implement structural chunking for current-code fixtures.
- Implement `GET /items` and `GET /items/{id}` for current-code items.
- Add basic dashboard and item detail rendering for fixture-backed current law.

Validation commands:

```bash
make ingest-current-code-fixtures
make api-test tests/test_current_code_ingestion.py tests/test_structural_chunking.py
make web-test
make smoke
```

Completion criteria:

- Fixture ingestion is idempotent.
- Chunks preserve section, heading, source URL, effective-date metadata, and `effective` status.
- Dashboard and item detail show current-law badges and source links.

## Phase 4: Legistar Fixture Ingestion Slice

Scope:

- Add sanitized representative Legistar fixtures for matters, histories, attachments metadata, events, event items, votes, and roll calls as available.
- Implement Legistar adapter interface using saved fixtures first.
- Normalize matters, actions, meetings, meeting items, and document metadata.
- Implement topic/date filters for controlled housing, zoning, development, and short-term-rental ingestion.
- Preserve unparseable attachment metadata with extraction failure status.

Validation commands:

```bash
make ingest-legistar-fixtures
make api-test tests/test_legistar_normalization.py tests/test_legistar_idempotency.py tests/test_meeting_ingestion.py
make web-test
make smoke
```

Completion criteria:

- Re-ingesting Legistar fixtures does not duplicate source records, legal items, actions, meetings, or documents.
- Proposed, agenda, passed-not-effective, historical, and unknown statuses are assigned deterministically from available fields.
- Dashboard shows recent matters and upcoming meetings from fixtures.
- Item detail shows status timeline and related meeting items.

## Phase 5: PostgreSQL Hybrid Retrieval

Scope:

- Add embeddings column and search-vector indexing.
- Implement deterministic filter parsing.
- Implement full-text retrieval.
- Implement vector retrieval with injectable embedding provider.
- Implement reciprocal-rank fusion, deduplication, and adjacent-chunk expansion.
- Add development retrieval debug storage and endpoint.

Validation commands:

```bash
make api-test tests/test_full_text_retrieval.py tests/test_vector_retrieval.py tests/test_rank_fusion.py tests/test_current_vs_proposed_filtering.py
make ingest-current-code-fixtures
make ingest-legistar-fixtures
make retrieval-smoke
```

Completion criteria:

- Lexical and vector tests pass using deterministic fixtures.
- Current-law queries retrieve current-code chunks without mixing proposed chunks.
- Proposed-law queries retrieve Legistar matter or agenda chunks with status labels.
- Debug endpoint shows filters, lexical results, vector results, fused scores, and selected context in development mode only.

## Phase 6: `/ask` Structured Answers and Citation Validation

Scope:

- Integrate OpenAI Responses API with configurable model names.
- Define Pydantic answer schema.
- Implement prompt construction using selected context.
- Validate citation IDs against retrieved context.
- Attempt one repair for invalid citations, then fail gracefully.
- Add graceful OpenAI-unavailable behavior.
- Build Ask UI with inline citations and source panel.

Validation commands:

```bash
make api-test tests/test_citation_validation.py tests/test_ask_response_validation.py
make ask-smoke
make web-test
make smoke
```

Completion criteria:

- `/ask` returns the structured answer contract.
- Nonexistent citation IDs are rejected or repaired.
- Answers include jurisdiction, status, dates, citations, caveats, confidence, and `not_legal_advice=true`.
- The Ask UI renders citations and source details.

## Phase 7: Controlled Live Legistar Sample

Scope:

- Implement live Legistar client with timeouts, retries, pagination, and polite pacing.
- Add command to ingest approximately 50 to 100 relevant Austin matters using topic/date filters.
- Save representative sanitized responses as fixtures.
- Document live ingestion risks and behavior.

Validation commands:

```bash
make legistar-smoke
make ingest-legistar-live SAMPLE_LIMIT=50 TOPIC=housing
make api-test tests/test_legistar_normalization.py tests/test_legistar_idempotency.py
```

Completion criteria:

- Live command handles the configured `austintexas` endpoint and can fail gracefully if unavailable.
- Live sample ingestion reports fetched, upserted, skipped, failed, and duration metrics.
- Newly observed endpoint shapes are captured as sanitized fixtures.

## Phase 8: Evaluation, Polish, and MVP Hardening

Scope:

- Add at least 20 evaluation questions with expected jurisdiction, status, required source documents, and answer-or-abstain expectation.
- Add Playwright e2e smoke covering dashboard, item detail, and ask.
- Tighten README and `.env.example`.
- Review logs for secret hygiene.
- Review diffs for unrelated changes.

Validation commands:

```bash
make eval
make api-test
make web-test
make lint
make format-check
make typecheck
make smoke
```

Completion criteria:

- MVP definition of done is satisfied.
- All documented commands exist and either pass or clearly document required optional credentials.
- Evaluation set includes current-law, proposed-law, upcoming-meeting, status, date, unsupported, and current-versus-proposed confusion cases.

## Deferred Decisions

- Full municipal-code ingestion strategy.
- Full LegiScan implementation.
- User accounts and production authentication.
- Address or parcel lookup.
- Maps.
- Notifications.
- Second search datastore.
- Background job infrastructure beyond direct commands and synchronous local ingestion.
- Advanced model-based query planning.

## Review Gate Before Implementation

Before Phase 1 implementation starts, confirm that:

- The team accepts `austintexas` as the default configurable Legistar client unless a better verified client is identified.
- The first vertical slice should prioritize fixture-backed current law before live Legistar ingestion.
- The normalized status vocabulary is sufficient for the MVP.
- The planned answer contract matches the desired frontend display.
