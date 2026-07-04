from app.ingestion.current_code import chunk_current_code_fixture, load_current_code_fixtures


def test_current_code_chunks_preserve_source_status_and_section_metadata() -> None:
    fixture = load_current_code_fixtures()[0]

    chunks = chunk_current_code_fixture(fixture)

    assert chunks
    first = chunks[0]
    assert first.heading_path == [fixture.heading]
    assert first.section_identifier == fixture.code_section
    assert first.metadata["jurisdiction"] == "City of Austin"
    assert first.metadata["legal_status"] == "effective"
    assert first.metadata["document_kind"] == "current_code"
    assert first.metadata["source_url"] == str(fixture.source_url)
    assert first.metadata["status_label"] == "current codified law"
    assert first.token_count > 0
