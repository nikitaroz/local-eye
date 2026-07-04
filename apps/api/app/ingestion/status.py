from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class NormalizedStatus(StrEnum):
    PROPOSED = "proposed"
    AGENDA = "agenda"
    PASSED_NOT_EFFECTIVE = "passed_not_effective"
    EFFECTIVE = "effective"
    HISTORICAL = "historical"
    UNKNOWN = "unknown"


HISTORICAL_STATUS_TERMS = (
    "withdrawn",
    "failed",
    "expired",
    "repealed",
    "superseded",
    "denied",
    "postponed indefinitely",
)

PROPOSED_STATUS_TERMS = (
    "agenda ready",
    "in committee",
    "pending",
    "referred",
    "draft",
    "introduced",
)

PASSED_STATUS_TERMS = ("approved", "passed", "adopted", "enacted")


def determine_current_code_status(*, is_current: bool, effective_at: datetime | None) -> str:
    if not is_current:
        return NormalizedStatus.HISTORICAL.value
    if effective_at is None:
        return NormalizedStatus.EFFECTIVE.value
    now = datetime.now(UTC)
    if effective_at <= now:
        return NormalizedStatus.EFFECTIVE.value
    return NormalizedStatus.PASSED_NOT_EFFECTIVE.value


def determine_legistar_matter_status(matter: dict[str, Any]) -> str:
    status_name = str(matter.get("MatterStatusName") or "").strip().lower()
    matter_type = str(matter.get("MatterTypeName") or "").strip().lower()
    passed_at = matter.get("MatterPassedDate")
    enactment_date = matter.get("MatterEnactmentDate")
    enactment_number = matter.get("MatterEnactmentNumber")

    if any(term in status_name for term in HISTORICAL_STATUS_TERMS):
        return NormalizedStatus.HISTORICAL.value

    if "public hearing" in matter_type and not passed_at:
        return NormalizedStatus.AGENDA.value

    if enactment_date or enactment_number:
        # Legistar enactment fields do not prove effective date by themselves.
        return NormalizedStatus.PASSED_NOT_EFFECTIVE.value

    if passed_at or any(term in status_name for term in PASSED_STATUS_TERMS):
        return NormalizedStatus.PASSED_NOT_EFFECTIVE.value

    if any(term in status_name for term in PROPOSED_STATUS_TERMS):
        return NormalizedStatus.PROPOSED.value

    return NormalizedStatus.UNKNOWN.value
