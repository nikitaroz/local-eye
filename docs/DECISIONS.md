# Austin Civic Radar Decisions

This log records material architectural and product decisions. New decisions should be appended rather than rewritten unless correcting an error.

## 2026-07-03: Use PostgreSQL as the Only Search Datastore for MVP

Decision: Use PostgreSQL, pgvector, and native PostgreSQL full-text search for retrieval.

Rationale: The MVP can meet hybrid retrieval needs without adding Elasticsearch, Qdrant, or another datastore. Keeping retrieval in PostgreSQL reduces local setup complexity and operational surface area.

Consequences: Ranking quality must be evaluated with the MVP corpus. A second search datastore requires documented measured need later.

## 2026-07-03: Keep Source-Specific Ingestion Behind Adapter Interfaces

Decision: Implement Austin Legistar and current-code fixtures as source adapters that preserve raw records before normalization.

Rationale: The shared model should support future Texas LegiScan ingestion without coupling core legal items to Legistar field names.

Consequences: Initial code will include a small adapter abstraction, but no broad orchestration framework.

## 2026-07-03: Default Legistar Client Slug to `austintexas`, Configurably

Decision: Configure live Austin Legistar ingestion with an overridable base URL and default it to `https://webapi.legistar.com/v1/austintexas` unless later verification identifies a better endpoint.

Rationale: Smoke testing found that `https://webapi.legistar.com/v1/austin/Matters?$top=1` returns a server configuration error, while `https://webapi.legistar.com/v1/austintexas/Matters?$top=1` returns valid Matter JSON.

Consequences: Documentation must mention the discrepancy with the initially expected `austin` client. Tests should rely on saved fixtures, not live endpoint availability.

## 2026-07-03: Start With Fixture-Backed Current Law Before Live Legistar

Decision: The first complete vertical slice after skeleton setup ingests curated current-code fixtures, chunks them structurally, browses them, and retrieves them.

Rationale: Current-law fixtures provide stable, credential-free data and allow early enforcement of citation, status, and current-versus-proposed separation requirements.

Consequences: Live Legistar support follows once idempotent ingestion, status labels, and retrieval behavior are proven locally.

## 2026-07-03: Deterministic Status Before Generation

Decision: Legal status is computed in deterministic application code and stored on legal items and documents before retrieval and generation.

Rationale: The product must not let the language model decide whether a proposal is current law or whether passed legislation is effective.

Consequences: Prompt context includes status labels from the database. Model output is validated against those labels and citations.

## 2026-07-03: Use Structured Output and Citation Validation for `/ask`

Decision: `/ask` returns a Pydantic-validated structured response, and every model-provided citation ID must exist in selected retrieval context.

Rationale: The application requires source-grounded civic information and must omit unsupported claims.

Consequences: Invalid citations are omitted from the final response. If the model returns no valid citations but retrieval found context, the API falls back to top retrieved chunks so every displayed citation still exists in selected context.

## 2026-07-03: Defer Full Municipal-Code and LegiScan Ingestion

Decision: The MVP includes only a curated current-code fixture corpus and an architectural extension point for LegiScan.

Rationale: Full municipal-code scraping and statewide legislative ingestion would expand scope before a single vertical slice is validated.

Consequences: The UI and API must clearly describe fixture current-law coverage as curated and incomplete.

## 2026-07-03: Phase 1 Skeleton Uses `uv`, mise, npm Workspaces, and pgvector Docker Image

Decision: Use `uv` for API dependency management, `mise` to pin and run Node.js/npm, npm workspaces for the web app, and `pgvector/pgvector:pg17` for local PostgreSQL.

Rationale: These choices keep local setup direct, avoid extra monorepo tooling, make the Node toolchain reproducible, and ensure pgvector is available from the first database-backed phase.

Consequences: Developers need `mise` installed to validate the web app. Web Make targets use `mise exec -- npm ...` instead of assuming global Node/npm.

## 2026-07-03: Legistar Fixture Ingestion Stores Attachment Metadata Before Text Extraction

Decision: Phase 4 ingests saved Austin Legistar Matter, Event, EventItem, and MatterAttachment records, but stores attachment documents as metadata-only records with `extraction_status = not_extracted`.

Rationale: The first Legistar slice should prove deterministic normalization, status separation, idempotency, and meeting linkage before adding PDF/DOC extraction complexity.

Consequences: The UI can link to primary attachment URLs and clearly show proposed/status metadata, but retrieval over attachment text waits for the document extraction phase.

## 2026-07-03: Use Deterministic Local Embeddings for Offline Retrieval Tests

Decision: Phase 5 populates fixture chunk embeddings with a deterministic local hashing vector while preserving the 1,536-dimension pgvector schema expected by `text-embedding-3-small`.

Rationale: Retrieval tests and local smoke commands must run without OpenAI credentials, while still exercising pgvector ranking and rank fusion in PostgreSQL.

Consequences: Local vector quality is only a development substitute. The `/ask` phase should generate query embeddings through the configured OpenAI embedding model when credentials are available, with graceful fallback when unavailable.

## 2026-07-03: Save Controlled Live Legistar Samples Before Ingestion

Decision: Demo-scale live Legistar ingestion first writes a sanitized JSON fixture to `data/fixtures/legistar/austin_legistar_live_sample.json`, then ingests through the same idempotent fixture path.

Rationale: The demo needs enough local records to browse and search, but tests should remain stable and offline. Saving the live response preserves representative source payloads and keeps normalization behavior reproducible after the network request finishes.

Consequences: `make ingest-legistar-live` can refresh local demo data from the network, while `make ingest-legistar-fixtures` can re-ingest the saved data without reaching Legistar. The sampler scans recent matters and events, prefers housing/zoning/property/development records, and has configurable lower and upper bounds so hackathon demos can trade speed for corpus size.

## 2026-07-03: Use Ollama for Local Ask Generation in the Hackathon Slice

Decision: `/ask` defaults to `AI_PROVIDER=ollama` with `qwen2.5:7b` for local answer drafting after PostgreSQL retrieval. If Ollama is unavailable, the API returns a conservative extractive answer from retrieved chunks.

Rationale: The demo should work locally without OpenAI credentials while preserving the product guardrails: deterministic status labels, retrieved context only, and citation validation.

Consequences: Embeddings remain the existing 1,536-dimension deterministic local vectors for this slice, avoiding a pgvector dimension migration. A future OpenAI Responses provider can be added behind the same ask service without changing the web contract.

## 2026-07-03: Add Stateless Personalized Recent-Development Digests

Decision: Add `/personalized-summary` as a fast personalization slice. The web app stores audience, topic, status, and lookback preferences in browser local storage and sends them with each digest request. The API selects recent normalized `legal_items` directly, then optionally uses Ollama to draft a concise summary with an extractive fallback.

Rationale: Open-ended RAG questions are useful but can feel slow in a demo. A preference digest gives users an immediate personalized entry point without user accounts, new auth, or another persistence table.

Consequences: The digest cites source item rows rather than document chunks and should be treated as a quick radar overview. Detailed legal explanations still belong in `/ask` and item detail pages where chunk-level citations are available.

## 2026-07-03: Pre-Generate Personalized Digests With a Preference-Keyed Cache

Decision: `/personalized-summary` now serves digests from an in-process TTL cache keyed by canonicalized preferences (lowercased, sorted topics and statuses, plus audience, lookback days, and limit). Responses carry `generated_at` and `cached` so the UI can show freshness. The web digest loads automatically from saved preferences on page load and refreshes with a debounce when preferences change, instead of waiting for a button click. TTL is configurable via `DIGEST_CACHE_TTL_SECONDS` (default 900).

Rationale: The digest should feel pre-generated: visitors with saved preferences see a summary immediately, and repeated identical preference combinations do not re-run local model generation during a demo.

Consequences: The cache is per-process and resets on API restart, which is acceptable for the local-first slice. If ingestion adds records mid-demo, cached digests can lag up to the TTL; lowering the TTL or restarting the API refreshes them.

## 2026-07-03: Ingest Live Legistar Data Directly and Generate Digests With the Local Model

Decision: `make ingest-legistar-live` now fetches a sanitized snapshot from the Legistar API and ingests it directly into PostgreSQL without writing an intermediate file. Refreshing the checked-in offline sample is a separate deliberate step, `make save-legistar-sample`. The personalized digest uses a dedicated `DIGEST_TIMEOUT_SECONDS` (default 30) instead of a hard 12-second cap, truncates long matter titles in the prompt, and passes `keep_alive` so the local Ollama model stays warm between generations.

Rationale: The previous 12-second cap made the digest fall back to the extractive template on every uncached request with a local 3B model, so the LLM path effectively never ran. The write-then-reingest live flow also conflated demo data refresh with corpus loading and leaked "fixture" wording into user-visible surfaces.

Consequences: The first uncached digest generation may take tens of seconds on modest hardware; the UI skeleton and preference-keyed cache absorb this. Saved sample JSONs under `data/fixtures/` remain the deterministic corpus for tests, and API-visible ingestion counters now report `samples_seen`.
