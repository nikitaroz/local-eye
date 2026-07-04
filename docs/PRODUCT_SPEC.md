# Austin Civic Radar Product Spec

## Purpose

Austin Civic Radar is a local-first civic-law intelligence application for Austin residents who need to understand housing, zoning, residential development, short-term-rental, and property-related City of Austin activity.

The product provides civic information only. It must not present itself as legal advice, and every user-facing legal or legislative claim must be supported by a primary-source citation.

## MVP User Outcomes

The MVP is complete when a developer can run the application locally, ingest saved fixtures, optionally ingest a controlled live Austin Legistar sample, browse normalized matters and meetings, and ask a housing or zoning question that receives a structured answer with valid citations and clear legal or legislative status.

The first vertical slice is intentionally narrow:

- City of Austin jurisdiction only.
- Austin Legistar matters, actions, meetings, agenda items, votes, and attachments where available.
- A small curated current-code fixture corpus for representative housing, zoning, development, and short-term-rental rules.
- PostgreSQL-backed hybrid retrieval using full-text search and pgvector.
- A minimal web experience covering dashboard, item detail, and ask.

## Primary Users

- Renters trying to understand proposals that could affect housing availability, leases, or short-term rentals.
- Homeowners trying to understand zoning, development, or property-use changes.
- Small-business owners tracking property-related local rules and upcoming council activity.
- Property developers following proposed and enacted local requirements.
- Civic researchers who need primary-source links rather than unsourced summaries.

## Core Questions

The product should support questions such as:

- What is Austin considering about short-term rentals?
- What housing-related matters are scheduled for an upcoming council meeting?
- Is this rule currently in effect or only proposed?
- What changed in the latest version?
- Which source documents support this explanation?

## Legal-Information Requirements

The system must distinguish the following statuses in storage, retrieval, and UI:

- Current codified law.
- Proposed legislation.
- Passed or enacted but not yet effective legislation.
- Repealed, superseded, or historical material.
- Meeting agenda material.
- Staff reports and supporting attachments.

The system must never combine current-law and proposed-law material in the same document chunk. Deterministic code computes normalized status from source fields, action history, enactment dates, effective dates, and curated fixture metadata. The language model may explain a status but may not invent, infer, or override it.

Every generated answer must include:

- Jurisdiction.
- Legal or legislative status.
- Relevant dates.
- Specific source-record or document-chunk citations.
- A distinction between source facts and clearly labeled inference.
- Caveats when source material is incomplete or contradictory.
- An informational-not-legal-advice notice.

If retrieved context does not support a claim, the system omits the claim or abstains.

## Data Sources

### Austin Legistar

Austin Legistar is the MVP dynamic source for municipal legislative activity. Source-specific ingestion remains behind an adapter interface so future sources can be added without changing the shared legal-item model.

Smoke-test result on 2026-07-03:

- `https://webapi.legistar.com/v1/austin` returned HTTP 404 at the base path.
- `https://webapi.legistar.com/v1/austin/Matters?$top=1` and `/Events?$top=1` returned a server error: `LegistarConnectionString setting is not set up in InSite for client: austin`.
- `https://webapi.legistar.com/v1/austintexas/Matters?$top=1` returned a valid Matter JSON array.

The implementation should therefore default to a configurable Legistar base of `https://webapi.legistar.com/v1/austintexas` unless later verification shows that the expected `austin` client becomes available. The configured URL must remain overridable through environment variables.

Representative live responses must be saved as sanitized fixtures before tests depend on endpoint behavior.

### Curated Current-Code Fixtures

The MVP does not ingest the entire Austin municipal code. It includes a small curated fixture corpus of representative current codified law. Each fixture contains:

- Exact source URL.
- Retrieval or publication date.
- Code section.
- Heading.
- Effective-date information when available.
- Raw text.
- Label indicating current codified law.

### Future LegiScan Extension

Texas LegiScan is an architectural extension point only. The first vertical slice should define shared adapter contracts and jurisdiction-neutral tables but must not implement full LegiScan ingestion.

## Initial API Surface

- `GET /health`
- `POST /admin/ingest/legistar`
- `POST /admin/ingest/current-code-fixtures`
- `GET /items`
- `GET /items/{id}`
- `GET /meetings/upcoming`
- `POST /ask`
- `GET /debug/retrieval/{request_id}` in development mode only

Administrative ingestion endpoints use a simple development-only token. Full authentication is out of scope for the MVP.

## Initial Web Screens

### Dashboard

Shows recently introduced or updated matters, upcoming meetings, topic and status filters, and clear badges for proposed, enacted, effective, historical, agenda, and supporting material.

### Item Detail

Shows title, identifier, summary, deterministic status timeline, important dates, related meeting items, attachments, primary-source links, and an explicit distinction between current and proposed rules.

### Ask

Allows natural-language questions, renders inline citations, and shows a source panel with source URL, document title, section, status, jurisdiction, dates, and excerpt.

## Non-Goals

- User accounts.
- Email or push notifications.
- Payments.
- Mobile applications.
- Full address or parcel lookup.
- Maps.
- Full municipal-code scraping.
- Full Texas LegiScan ingestion.
- Every Austin policy topic.
- Production-scale distributed infrastructure.
- Fine-tuning.
- Autonomous legal conclusions.

## Success Metrics for the MVP

- A local developer can ingest fixtures and browse normalized data without external credentials.
- Re-ingesting the same fixture data does not create duplicates.
- `/ask` returns structured responses whose citation IDs all exist in retrieved context.
- Current-law questions do not cite proposed-law chunks, and proposed-law questions do not cite current-law chunks unless explicitly comparing them with clear labels.
- The minimal e2e smoke test confirms the dashboard, item detail, and ask flow are reachable.
