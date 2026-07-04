# Austin Civic Radar Engineering Instructions

## Product principles

* This product provides civic information, not legal advice.
* Primary government sources are authoritative; generated summaries are secondary.
* Never represent proposed legislation as current law.
* Never represent passed legislation as effective without checking effective-date information.
* Every user-facing legal or legislative claim must have a valid source citation.
* When sources are incomplete or contradictory, state uncertainty rather than guessing.

## Architecture

* Use PostgreSQL, pgvector and PostgreSQL full-text search.
* Do not add a second search datastore without a documented measured need.
* Prefer direct code over large orchestration frameworks.
* Keep source-specific ingestion behind adapter interfaces.
* Preserve raw source records before normalization.
* Make ingestion idempotent.
* Make AI model names configurable.
* Keep deterministic business rules outside language-model prompts.

## Scope

* Complete one vertical slice before expanding.
* Current MVP source: Austin Legistar.
* Current MVP topic: housing, zoning, development and short-term rentals.
* Current-law material comes from a small curated fixture corpus.
* LegiScan support is an architectural extension point, not an initial implementation requirement.
* Do not add auth, notifications, payments, maps or broad scraping during the first slice.

## Quality

* Add or update tests for every behavior change.
* Run formatting, lint, type checks and relevant tests before marking work complete.
* Do not claim a command passed unless it was run.
* Prefer saved fixtures for external API tests.
* Validate all model-generated citation IDs against retrieved context.
* Treat ingestion duplicates, partial upstream failures and malformed documents as normal failure modes.
* Use structured logs and request IDs.

## Workflow

* Plan multi-file or architectural work before editing.
* Keep commits and diffs narrowly scoped.
* Record material decisions in `docs/DECISIONS.md`.
* Update README and `.env.example` whenever setup changes.
* Ask only when blocked by a decision that cannot safely be deferred.
* Do not modify unrelated files.
* Do not commit credentials, tokens or generated secrets.

## Standard validation

The repository must provide documented commands for:

* Starting dependencies.
* Applying migrations.
* Running API tests.
* Running web tests.
* Running lint and formatting.
* Running type checks.
* Running the end-to-end smoke test.
* Ingesting local fixtures.
* Ingesting a controlled live Legistar sample.
