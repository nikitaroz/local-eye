from datetime import UTC, datetime, timedelta

from app.ingestion.status import determine_current_code_status, determine_legistar_matter_status


def test_current_code_status_is_effective_when_current_without_effective_date() -> None:
    assert determine_current_code_status(is_current=True, effective_at=None) == "effective"


def test_current_code_status_is_passed_not_effective_for_future_effective_date() -> None:
    future = datetime.now(UTC) + timedelta(days=30)

    assert (
        determine_current_code_status(is_current=True, effective_at=future)
        == "passed_not_effective"
    )


def test_current_code_status_is_historical_when_not_current() -> None:
    assert determine_current_code_status(is_current=False, effective_at=None) == "historical"


def test_legistar_status_is_proposed_for_agenda_ready_matter() -> None:
    matter = {"MatterStatusName": "Agenda Ready", "MatterTypeName": "Ordinance"}

    assert determine_legistar_matter_status(matter) == "proposed"


def test_legistar_status_is_passed_not_effective_when_passed_date_exists() -> None:
    matter = {"MatterStatusName": "Approved", "MatterPassedDate": "2026-01-15T00:00:00"}

    assert determine_legistar_matter_status(matter) == "passed_not_effective"


def test_legistar_status_is_historical_for_withdrawn_matter() -> None:
    matter = {"MatterStatusName": "Withdrawn"}

    assert determine_legistar_matter_status(matter) == "historical"


def test_legistar_status_is_agenda_for_unpassed_public_hearing() -> None:
    matter = {"MatterStatusName": "Agenda Ready", "MatterTypeName": "Public Hearing"}

    assert determine_legistar_matter_status(matter) == "agenda"


def test_legistar_status_is_unknown_when_fields_do_not_support_status() -> None:
    matter = {"MatterStatusName": "Filed"}

    assert determine_legistar_matter_status(matter) == "unknown"
