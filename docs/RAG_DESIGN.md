# Austin Civic Radar RAG Design

## Principles

- Retrieval is PostgreSQL-only: native full-text search plus pgvector.
- Deterministic filters and status rules run before model generation.
- The language model receives bounded source context and may explain only what the context supports.
- Every citation returned by the model must match a retrieved `document_chunks.id`.
- Current-law and proposed-law material are chunked and filtered separately to avoid accidental blending.

## Chunking

Chunk boundaries prefer source structure over arbitrary token windows.

Preferred boundaries:

- Code section.
- Subsection.
- Heading.
- Ordinance provision.
- Agenda item.
- Staff-report section.

Chunk metadata must include:

- `document_id`.
- `section_identifier`.
- `heading_path`.
- `jurisdiction`.
- `legal_status`.
- `document_kind`.
- `effective_at`.
- `published_at`.
- `source_url`.
- Page or source location when available.

When a structured section is too long, split within that section on paragraph boundaries while preserving the same status and section metadata. Do not combine chunks from different legal statuses.

## Retrieval Pipeline

1. Accept the user question and request ID.
2. Parse deterministic filters where possible:
   - Jurisdiction.
   - Current versus proposed.
   - Topic.
   - Date range.
   - Document type.
3. Run PostgreSQL full-text search against `document_chunks.search_vector` with filters.
4. Generate a query embedding and run pgvector similarity search with the same filters.
5. Merge lexical and vector rankings with reciprocal-rank fusion.
6. Deduplicate overlapping chunks by `document_id`, `section_identifier`, and text hash.
7. Expand to adjacent chunks when the selected chunk is part of a multi-chunk section or when context would otherwise omit a needed heading or definition.
8. Select approximately 8 to 12 high-quality chunks for generation.
9. Store retrieval debug details in development mode.

## Filter Parsing

The first implementation uses simple deterministic parsing, not model-based query planning.

Examples:

- Mentions of `current`, `in effect`, `codified`, or `law now` prefer `legal_status='effective'` and `document_kind='current_code'` unless the question asks for comparison.
- Mentions of `considering`, `proposed`, `upcoming`, `scheduled`, `hearing`, or `vote` prefer `proposed`, `agenda`, and meeting-related documents.
- Mentions of `short-term rental`, `STR`, `zoning`, `housing`, `development`, `site plan`, or `occupancy` become topic terms for lexical search and query text for vector search.
- Explicit dates become `published_at`, `starts_at`, `introduced_at`, or `effective_at` filters depending on context.

If filters are ambiguous, retrieval should include both statuses only when the answer can clearly label them separately.

## Full-Text Search

Use PostgreSQL `websearch_to_tsquery` or `plainto_tsquery` depending on query quality. Search `document_chunks.search_vector` and boost title, section, and heading text by including them in the generated vector or a weighted tsvector.

The query should return a configurable top N, initially 30.

## Vector Search

Use OpenAI embeddings with `text-embedding-3-small`, storing 1,536-dimensional vectors. The vector query returns a configurable top N, initially 30.

For tests, use deterministic local fixture vectors rather than live OpenAI calls where possible. Integration tests that call OpenAI are optional and skipped unless credentials are configured.

## Rank Fusion

Use reciprocal-rank fusion:

```text
score(chunk) = sum(1 / (k + rank_i))
```

where `k` defaults to 60 and `rank_i` is the one-based rank from lexical or vector search. This is simple, transparent, and adequate for the MVP.

## Generation Context

Each context chunk passed to the model includes:

- Citation ID: `document_chunks.id`.
- Jurisdiction.
- Legal status.
- Document kind.
- Title.
- Section.
- Relevant dates.
- Source URL.
- Excerpt text.

The prompt must tell the model:

- Do not cite IDs that are not present in the context.
- Do not treat proposed legislation as current law.
- Do not treat passed legislation as effective without an effective date or deterministic status.
- State uncertainty when context is incomplete.
- Return structured JSON matching the answer schema.

Deterministic code, not the model, supplies normalized status labels in context.

## Answer Contract

The `/ask` response shape is:

```json
{
  "answer": "Plain-language explanation",
  "summary": "One-paragraph summary",
  "jurisdictions": ["City of Austin"],
  "statuses": [
    {
      "label": "proposed",
      "effective_date": null
    }
  ],
  "citations": [
    {
      "citation_id": "chunk UUID",
      "title": "Document title",
      "section": "Section identifier",
      "source_url": "Primary source URL",
      "supporting_excerpt": "Short supporting excerpt"
    }
  ],
  "important_dates": [],
  "caveats": [],
  "confidence": "high",
  "not_legal_advice": true
}
```

Pydantic validates this response. Citation validation then checks that every `citation_id` exists in selected context. If validation fails, the API should attempt one repair call with the original context and explicit invalid-citation feedback. If repair fails, return a graceful validation error rather than an unsupported answer.

## Unsupported Questions

If retrieval does not support an answer, `/ask` should abstain and explain what information is missing. It should still cite any sources that support the abstention, such as a lack of effective-date information in the retrieved record.

## Debug Output

In development mode only, `GET /debug/retrieval/{request_id}` returns:

- Query filters.
- Lexical results.
- Vector results.
- Fused scores.
- Selected context.
- Retrieval timings.
- Generation latency and token usage when available.

Debug output must not include secrets or unnecessary personal information.

## Evaluation Set

Create at least 20 evaluation cases in `evals/` split among:

- Current-law questions.
- Proposed-law questions.
- Upcoming-meeting questions.
- Status questions.
- Date questions.
- Unsupported or unanswerable questions.
- Questions designed to tempt confusion between current and proposed law.

Each evaluation includes expected jurisdiction, expected status, required source documents, and whether the system should answer or abstain.
