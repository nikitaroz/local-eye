import json
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import structlog
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Jurisdiction, LegalItem
from app.schemas.personalization import (
    PersonalizationPreferences,
    PersonalizedSummaryResponse,
    PersonalizedSummarySource,
)
from app.services.ask import truncate

logger = structlog.get_logger(__name__)

DEFAULT_TOPICS = ["housing", "zoning", "development", "short-term rental"]
ALLOWED_STATUSES = {"effective", "proposed", "agenda", "passed_not_effective", "historical"}


def normalize_topics(topics: list[str]) -> list[str]:
    normalized = [topic.strip().lower() for topic in topics if topic.strip()]
    return normalized or DEFAULT_TOPICS


def normalize_statuses(statuses: list[str]) -> list[str]:
    normalized = [status.strip().lower() for status in statuses if status.strip()]
    return [status for status in normalized if status in ALLOWED_STATUSES]


def relevant_date(item: LegalItem) -> datetime | None:
    return (
        item.introduced_at
        or item.passed_at
        or item.effective_at
        or item.updated_at
        or item.created_at
    )


def source_from_row(item: LegalItem, jurisdiction_name: str) -> PersonalizedSummarySource:
    date_value = relevant_date(item)
    return PersonalizedSummarySource(
        id=str(item.id),
        title=item.title,
        identifier=item.identifier,
        status=item.normalized_status,
        item_kind=item.item_kind,
        jurisdiction=jurisdiction_name,
        source_url=item.source_url,
        relevant_date=date_value.isoformat() if date_value else None,
        excerpt=truncate(item.description or item.title, 180),
    )


async def select_recent_sources(
    session: AsyncSession,
    preferences: PersonalizationPreferences,
    limit: int,
) -> list[PersonalizedSummarySource]:
    topics = normalize_topics(preferences.topics)
    statuses = normalize_statuses(preferences.statuses)
    since = datetime.now(UTC) - timedelta(days=preferences.days)

    topic_conditions = []
    score_parts = []
    for topic in topics:
        pattern = f"%{topic}%"
        condition = or_(LegalItem.title.ilike(pattern), LegalItem.description.ilike(pattern))
        topic_conditions.append(condition)
        score_parts.append(case((condition, 1), else_=0))

    score = sum(score_parts) if score_parts else case((LegalItem.id.is_not(None), 0), else_=0)
    date_expr = func.coalesce(
        LegalItem.introduced_at,
        LegalItem.passed_at,
        LegalItem.effective_at,
        LegalItem.updated_at,
        LegalItem.created_at,
    )

    stmt = (
        select(LegalItem, Jurisdiction.name, score.label("topic_score"))
        .join(Jurisdiction, Jurisdiction.id == LegalItem.jurisdiction_id)
        .where(date_expr >= since)
        .order_by(score.desc(), date_expr.desc(), LegalItem.title.asc())
        .limit(limit)
    )
    if topic_conditions:
        stmt = stmt.where(or_(*topic_conditions))
    if statuses:
        stmt = stmt.where(LegalItem.normalized_status.in_(statuses))

    rows = (await session.execute(stmt)).all()
    return [source_from_row(item, jurisdiction_name) for item, jurisdiction_name, _score in rows]


def fallback_summary(
    sources: list[PersonalizedSummarySource], preferences: PersonalizationPreferences
) -> tuple[str, list[str], list[str]]:
    if not sources:
        return (
            "No recent developments matched these preferences in the local "
            "Austin Civic Radar corpus.",
            [],
            ["The local corpus may be incomplete or the selected filters may be too narrow."],
        )

    topics = ", ".join(normalize_topics(preferences.topics)[:4])
    audience = preferences.audience.strip() or "resident"
    status_counts: dict[str, int] = {}
    for source in sources:
        status_counts[source.status] = status_counts.get(source.status, 0) + 1
    status_text = ", ".join(f"{count} {status}" for status, count in sorted(status_counts.items()))
    highlights = [f"{source.identifier or 'Item'}: {source.title}" for source in sources[:3]]
    summary = (
        f"For a {audience} watching {topics}, there are {len(sources)} recent "
        f"matching Austin records: "
        f"{status_text}. Start with the source cards below."
    )
    return (
        summary,
        highlights,
        ["This digest is generated from normalized local source records, not legal advice."],
    )


def build_digest_prompt(
    sources: list[PersonalizedSummarySource], preferences: PersonalizationPreferences
) -> str:
    source_text = "\n".join(
        [
            f"[{index}] {source.identifier or source.id} | {source.status} | "
            f"{source.relevant_date or 'date unavailable'} | {truncate(source.title, 140)}"
            for index, source in enumerate(sources, start=1)
        ]
    )
    return f"""
You are Austin Civic Radar. Create a tiny personalized civic-information briefing
for the selected preferences.

Rules:
- Use only the source rows below.
- Do not call proposed items current law.
- Do not provide legal advice.
- Keep it extremely concise for a live demo.
- Summary: maximum 35 words.
- Highlights: exactly 3 bullets, maximum 12 words each.
- Caveats: maximum 1 short caveat.

Return only JSON with this shape:
{{"summary":"one sentence","highlights":["b1","b2","b3"],"caveats":["short caveat"]}}

Preferences:
audience: {preferences.audience}
topics: {", ".join(normalize_topics(preferences.topics))}
statuses: {", ".join(normalize_statuses(preferences.statuses)) or "any"}
days: {preferences.days}

Source rows:
{source_text}
""".strip()


def parse_digest_json(raw_text: str) -> dict[str, Any]:
    try:
        value = json.loads(raw_text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw_text, flags=re.DOTALL)
    if not match:
        raise ValueError("digest response did not contain JSON")
    value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("digest JSON was not an object")
    return value


async def call_ollama_digest(
    sources: list[PersonalizedSummarySource],
    preferences: PersonalizationPreferences,
    settings: Settings,
) -> tuple[str, list[str], list[str]]:
    started = time.perf_counter()
    model = settings.ollama_digest_model or settings.ollama_generation_model
    async with httpx.AsyncClient(
        base_url=settings.ollama_base_url.rstrip("/"),
        timeout=httpx.Timeout(settings.digest_timeout_seconds),
    ) as client:
        response = await client.post(
            "/api/generate",
            json={
                "model": model,
                "prompt": build_digest_prompt(sources, preferences),
                "stream": False,
                "format": "json",
                "keep_alive": "15m",
                "options": {"temperature": 0.1, "num_predict": 120, "num_ctx": 2048},
            },
        )
        response.raise_for_status()
        payload = response.json()
    logger.info(
        "personalized_digest_generation_completed",
        model=model,
        latency_ms=(time.perf_counter() - started) * 1000,
        eval_count=payload.get("eval_count"),
    )
    parsed = parse_digest_json(str(payload.get("response") or ""))
    summary = str(parsed.get("summary") or "").strip()
    highlights = [
        str(value).strip() for value in parsed.get("highlights", []) if str(value).strip()
    ]
    caveats = [str(value).strip() for value in parsed.get("caveats", []) if str(value).strip()]
    if not summary:
        raise ValueError("digest summary was empty")
    return truncate(summary, 260), highlights[:3], caveats[:1]


def preference_cache_key(preferences: PersonalizationPreferences, limit: int) -> str:
    canonical = {
        "topics": sorted(normalize_topics(preferences.topics)),
        "audience": preferences.audience.strip().lower(),
        "statuses": sorted(normalize_statuses(preferences.statuses)),
        "days": preferences.days,
        "limit": limit,
    }
    return json.dumps(canonical, sort_keys=True)


_digest_cache: dict[str, tuple[float, PersonalizedSummaryResponse]] = {}


def read_cached_digest(key: str, ttl_seconds: float) -> PersonalizedSummaryResponse | None:
    entry = _digest_cache.get(key)
    if entry is None:
        return None
    stored_at, response = entry
    if time.monotonic() - stored_at > ttl_seconds:
        del _digest_cache[key]
        return None
    return response.model_copy(update={"cached": True})


def store_cached_digest(key: str, response: PersonalizedSummaryResponse) -> None:
    _digest_cache[key] = (time.monotonic(), response)


def clear_digest_cache() -> None:
    _digest_cache.clear()


async def get_personalized_summary(
    session: AsyncSession,
    preferences: PersonalizationPreferences,
    settings: Settings,
    limit: int = 5,
) -> PersonalizedSummaryResponse:
    """Return a digest for these preferences, reusing a pre-generated one when fresh."""
    key = preference_cache_key(preferences, limit)
    cached = read_cached_digest(key, settings.digest_cache_ttl_seconds)
    if cached is not None:
        logger.info("personalized_digest_cache_hit", cache_key=key)
        return cached
    response = await build_personalized_summary(session, preferences, settings, limit=limit)
    store_cached_digest(key, response)
    return response


async def build_personalized_summary(
    session: AsyncSession,
    preferences: PersonalizationPreferences,
    settings: Settings,
    limit: int = 5,
) -> PersonalizedSummaryResponse:
    sources = await select_recent_sources(session, preferences, limit)
    provider = settings.ai_provider.lower().strip()
    model_provider = "extractive"
    model_name: str | None = None

    if provider == "ollama" and sources:
        try:
            summary, highlights, caveats = await call_ollama_digest(sources, preferences, settings)
            model_provider = "ollama"
            model_name = settings.ollama_digest_model or settings.ollama_generation_model
        except Exception as exc:
            logger.warning("personalized_digest_generation_failed", error=str(exc))
            summary, highlights, caveats = fallback_summary(sources, preferences)
            caveats.append(
                "Local Ollama generation was unavailable, so a fast extractive digest was used."
            )
    else:
        summary, highlights, caveats = fallback_summary(sources, preferences)

    if "This is civic information, not legal advice." not in caveats:
        caveats.append("This is civic information, not legal advice.")

    return PersonalizedSummaryResponse(
        summary=summary,
        highlights=highlights,
        preferences=preferences,
        sources=sources,
        caveats=caveats,
        model_provider=model_provider,
        model_name=model_name,
        generated_at=datetime.now(UTC).isoformat(),
        cached=False,
        not_legal_advice=True,
    )
