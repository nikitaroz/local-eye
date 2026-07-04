import json
import re
import time
from typing import Any

import httpx
import structlog

from app.core.config import Settings
from app.rag.retrieval import RetrievalHit, RetrievalResult, retrieve_context
from app.schemas.ask import AnswerCitation, AnswerStatus, AskResponse, ImportantDate, ModelAnswer

logger = structlog.get_logger(__name__)

CONFIDENCE_VALUES = {"high", "medium", "low"}
DOCUMENT_KIND_LABELS = {
    "agenda_item": "meeting agenda item",
    "current_code": "current code section",
    "proposed_ordinance": "proposed ordinance",
    "staff_report": "staff report",
    "supporting_attachment": "supporting attachment",
}
STATUS_LABELS = {
    "agenda": "on an agenda",
    "effective": "currently in effect",
    "historical": "historical",
    "passed_not_effective": "passed but not yet effective",
    "proposed": "proposed",
}


def truncate(value: str, limit: int = 420) -> str:
    normalized = " ".join(value.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 1].rstrip() + "..."


def short_excerpt(value: str, limit: int = 210) -> str:
    normalized = " ".join(value.split())
    normalized = re.sub(r"\b\d{1,3}\s+(?=[A-Z][a-z])", "", normalized)
    normalized = re.sub(r"\b\d{1,3}\s+(?=\()", "", normalized)
    normalized = re.sub(r"\bDraft \d{1,2}/\d{1,2}/\d{4} Page \d+ of \d+\b", " ", normalized)
    normalized = re.sub(r"\bCOA Law Department\b", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    candidates = re.split(r"(?<=[.!?])\s+", normalized)
    skip_terms = (
        "coa law department",
        "council meeting backup",
        "file id:",
        "draft ",
        "page ",
        "passed and approved",
        "approved:",
        "attest:",
    )
    useful_verbs = (
        "must",
        "may",
        "shall",
        "requires",
        "applies",
        "allows",
        "prohibits",
        "amends",
        "rezoning",
        "provide",
        "comply",
        "takes effect",
    )
    for sentence in candidates[:8]:
        sentence = sentence.strip()
        lowered = sentence.lower()
        if len(sentence.split()) < 8:
            continue
        if any(term in lowered for term in skip_terms):
            continue
        if any(verb in lowered for verb in useful_verbs):
            return truncate(sentence, limit)
    for sentence in candidates[:8]:
        sentence = sentence.strip()
        if len(sentence.split()) >= 8:
            return truncate(sentence, limit)
    return truncate(normalized, limit)


def status_phrase(statuses: list[str]) -> str:
    labels = [STATUS_LABELS.get(status, status.replace("_", " ")) for status in statuses]
    if len(labels) == 1:
        return labels[0]
    return ", ".join(labels[:-1]) + f", and {labels[-1]}"


def status_intro(statuses: list[str], jurisdiction: str) -> str:
    if statuses == ["effective"]:
        return (
            f"The matching {jurisdiction} sources are marked as current code, so they represent "
            "rules currently in effect in this local corpus."
        )
    if set(statuses).issubset({"agenda", "proposed", "passed_not_effective"}):
        return (
            f"The matching {jurisdiction} sources are not current code. They are "
            f"{status_phrase(statuses)}, so treat them as civic activity to watch "
            "rather than rules now in effect."
        )
    return f"The matching {jurisdiction} sources include material marked {status_phrase(statuses)}."


def source_label(hit: RetrievalHit) -> str:
    kind = DOCUMENT_KIND_LABELS.get(hit.document_kind, hit.document_kind.replace("_", " "))
    status = STATUS_LABELS.get(hit.legal_status, hit.legal_status.replace("_", " "))
    return f"{kind}, {status}"


def hit_context_block(hit: RetrievalHit, index: int) -> str:
    return "\n".join(
        [
            f"[{index}] citation_id: {hit.chunk_id}",
            f"title: {hit.title}",
            f"jurisdiction: {hit.jurisdiction}",
            f"status: {hit.legal_status}",
            f"document_kind: {hit.document_kind}",
            f"section: {hit.section_identifier or 'not provided'}",
            f"source_url: {hit.source_url}",
            f"text: {truncate(hit.text, 650)}",
        ]
    )


def build_prompt(question: str, context: list[RetrievalHit]) -> str:
    context_text = "\n\n".join(
        hit_context_block(hit, index) for index, hit in enumerate(context, start=1)
    )
    return f"""
You are Austin Civic Radar, an informational civic-law assistant. You are not a lawyer
and you do not provide legal advice.

Answer the user's question using only the retrieved context below. Do not add facts that
are not supported by the context. Do not decide legal status yourself; use only the
status labels shown in context. Clearly distinguish current codified law from proposed
legislation, agenda material, and other non-current sources.

Return only JSON with this shape:
{{
  "answer": "plain-language answer, 120 words maximum",
  "summary": "one sentence, 30 words maximum",
  "citation_ids": ["exact citation_id values used"],
  "caveats": ["source limitations or uncertainty"],
  "confidence": "high | medium | low"
}}

If the context does not support an answer, say so and cite the closest relevant context
only if it is genuinely relevant.
Keep the answer concise. Prefer 2 short paragraphs or fewer.
Never mention citation_id values or bracket numbers inside the "answer" or "summary" text;
they belong only in the "citation_ids" array.

Question: {question}

Retrieved context:
{context_text}
""".strip()


def parse_json_object(raw_text: str) -> dict[str, Any]:
    try:
        value = json.loads(raw_text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw_text, flags=re.DOTALL)
    if not match:
        raise ValueError("model response did not contain a JSON object")
    value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("model JSON response was not an object")
    return value


async def call_ollama(
    question: str, context: list[RetrievalHit], settings: Settings
) -> ModelAnswer:
    prompt = build_prompt(question, context)
    started = time.perf_counter()
    model = settings.ollama_ask_model or settings.ollama_generation_model
    async with httpx.AsyncClient(
        base_url=settings.ollama_base_url.rstrip("/"),
        timeout=httpx.Timeout(min(settings.ask_llm_timeout_seconds, settings.llm_timeout_seconds)),
    ) as client:
        response = await client.post(
            "/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "keep_alive": "15m",
                "options": {"temperature": 0.1, "num_predict": 360, "num_ctx": 2048},
            },
        )
        response.raise_for_status()
        payload = response.json()

    logger.info(
        "ollama_generation_completed",
        model=model,
        latency_ms=(time.perf_counter() - started) * 1000,
        total_duration=payload.get("total_duration"),
        prompt_eval_count=payload.get("prompt_eval_count"),
        eval_count=payload.get("eval_count"),
    )
    return ModelAnswer.model_validate(parse_json_object(str(payload.get("response") or "")))


def extractive_answer(
    question: str, context: list[RetrievalHit], caveat: str | None = None
) -> ModelAnswer:
    if not context:
        return ModelAnswer(
            answer=(
                "I could not find source material in the local Austin Civic Radar corpus that "
                "supports an answer to this question."
            ),
            summary="No supported answer was found in the local retrieved context.",
            citation_ids=[],
            caveats=["The local corpus may be incomplete."],
            confidence="low",
        )

    statuses = sorted({hit.legal_status for hit in context})
    jurisdictions = sorted({hit.jurisdiction for hit in context})
    jurisdiction = ", ".join(jurisdictions)
    top_hits = context[:3]
    source_lines = [f"- {hit.title}: {short_excerpt(hit.text)}" for hit in top_hits]
    caveats = [
        "This answer is based only on the cited local source records.",
    ]
    if any(hit.document_kind == "supporting_attachment" for hit in top_hits):
        caveats.append(
            "Some Legistar attachments may be metadata-only unless extraction is marked available."
        )
    if caveat:
        caveats.append(caveat)

    source_types = sorted(
        {
            DOCUMENT_KIND_LABELS.get(hit.document_kind, hit.document_kind.replace("_", " "))
            for hit in top_hits
        }
    )
    summary = (
        f"Found {len(top_hits)} cited {jurisdiction} sources marked {status_phrase(statuses)}: "
        f"{', '.join(hit.title for hit in top_hits)}."
    )

    return ModelAnswer(
        answer="\n\n".join(
            [
                status_intro(statuses, jurisdiction),
                "Key source-backed points:\n" + "\n".join(source_lines),
                f"Status: {status_phrase(statuses)}. Source type: " + "; ".join(source_types) + ".",
            ]
        ),
        summary=summary,
        citation_ids=[str(hit.chunk_id) for hit in top_hits],
        caveats=caveats,
        confidence="medium" if context else "low",
    )


UUID_REGEX = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
CITATION_MENTION_PATTERN = re.compile(
    rf"\s*\(?(?:as per|per|see|from)?\s*(?:citation[_ ]?ids?|citations?|source ids?)\s*:?\s*"
    rf"{UUID_REGEX}(?:\s*(?:,|and)\s*{UUID_REGEX})*\)?",
    flags=re.IGNORECASE,
)
BARE_UUID_PATTERN = re.compile(rf"\s*\(?{UUID_REGEX}\)?", flags=re.IGNORECASE)


def scrub_citation_ids(value: str) -> str:
    # Small local models occasionally leak citation UUIDs into prose; drop the mention.
    cleaned = CITATION_MENTION_PATTERN.sub("", value)
    cleaned = BARE_UUID_PATTERN.sub("", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return cleaned.strip()


def citation_from_hit(hit: RetrievalHit) -> AnswerCitation:
    return AnswerCitation(
        citation_id=str(hit.chunk_id),
        title=hit.title,
        section=hit.section_identifier,
        source_url=hit.source_url,
        supporting_excerpt=truncate(hit.text, 360),
    )


def statuses_from_context(context: list[RetrievalHit]) -> list[AnswerStatus]:
    by_status: dict[str, str | None] = {}
    for hit in context:
        effective_at = hit.metadata.get("effective_at")
        if effective_at is not None and not isinstance(effective_at, str):
            effective_at = str(effective_at)
        by_status.setdefault(hit.legal_status, effective_at)
    return [
        AnswerStatus(label=label, effective_date=effective_at)
        for label, effective_at in sorted(by_status.items())
    ]


def dates_from_context(context: list[RetrievalHit]) -> list[ImportantDate]:
    seen: set[tuple[str, str]] = set()
    dates: list[ImportantDate] = []
    for hit in context:
        for key, label in [("effective_at", "Effective"), ("published_at", "Published")]:
            value = hit.metadata.get(key)
            if not value:
                continue
            date_value = str(value)
            dedupe_key = (label, date_value)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            dates.append(ImportantDate(label=label, date=date_value))
    return dates[:6]


def finalize_answer(
    *,
    model_answer: ModelAnswer,
    retrieval: RetrievalResult,
    settings: Settings,
    provider: str,
) -> AskResponse:
    context_by_id = {str(hit.chunk_id): hit for hit in retrieval.selected_context}
    valid_ids = [
        citation_id for citation_id in model_answer.citation_ids if citation_id in context_by_id
    ]
    if not valid_ids and retrieval.selected_context:
        valid_ids = [str(hit.chunk_id) for hit in retrieval.selected_context[:3]]

    selected_hits = [context_by_id[citation_id] for citation_id in valid_ids]
    confidence = model_answer.confidence.lower()
    if confidence not in CONFIDENCE_VALUES:
        confidence = "medium"
    if not selected_hits:
        confidence = "low"

    caveats = list(model_answer.caveats)
    if len(valid_ids) != len(model_answer.citation_ids):
        caveats.append(
            "One or more model citation IDs were omitted because they were not in "
            "the retrieved context."
        )
    caveats.append("This is civic information from source records, not legal advice.")

    return AskResponse(
        answer=scrub_citation_ids(model_answer.answer),
        summary=scrub_citation_ids(model_answer.summary),
        jurisdictions=sorted({hit.jurisdiction for hit in selected_hits}),
        statuses=statuses_from_context(selected_hits),
        citations=[citation_from_hit(hit) for hit in selected_hits],
        important_dates=dates_from_context(selected_hits),
        caveats=caveats,
        confidence=confidence,
        not_legal_advice=True,
        request_id=retrieval.request_id,
        debug_url=f"/debug/retrieval/{retrieval.request_id}",
        model_provider=provider,
        model_name=(settings.ollama_ask_model or settings.ollama_generation_model)
        if provider == "ollama"
        else None,
    )


async def answer_question(
    session: Any, question: str, settings: Settings, commit: bool = True
) -> AskResponse:
    retrieval = await retrieve_context(session, question, commit=False)
    selected_context = retrieval.selected_context[: settings.ask_context_chunks]
    retrieval = RetrievalResult(
        request_id=retrieval.request_id,
        filters=retrieval.filters,
        lexical_results=retrieval.lexical_results,
        vector_results=retrieval.vector_results,
        fused_results=retrieval.fused_results,
        selected_context=selected_context,
        timings_ms=retrieval.timings_ms,
    )
    provider = (settings.ask_ai_provider or settings.ai_provider).lower().strip()

    if not retrieval.selected_context:
        model_answer = extractive_answer(question, [])
        if commit:
            await session.commit()
        else:
            await session.flush()
        return finalize_answer(
            model_answer=model_answer,
            retrieval=retrieval,
            settings=settings,
            provider="extractive",
        )

    if provider == "ollama":
        try:
            model_answer = await call_ollama(question, retrieval.selected_context, settings)
            final_provider = "ollama"
        except Exception as exc:
            logger.warning("ollama_generation_failed", error=str(exc))
            model_answer = extractive_answer(
                question,
                retrieval.selected_context,
                caveat=(
                    "Local Ollama generation was unavailable, so an extractive fallback was used."
                ),
            )
            final_provider = "extractive"
    else:
        model_answer = extractive_answer(question, retrieval.selected_context)
        final_provider = "extractive"

    if commit:
        await session.commit()
    else:
        await session.flush()
    return finalize_answer(
        model_answer=model_answer,
        retrieval=retrieval,
        settings=settings,
        provider=final_provider,
    )
