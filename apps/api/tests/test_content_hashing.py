from app.ingestion.hashing import canonical_json, content_hash


def test_canonical_json_sorts_nested_keys() -> None:
    left = {"b": 2, "a": {"d": 4, "c": 3}}
    right = {"a": {"c": 3, "d": 4}, "b": 2}

    assert canonical_json(left) == canonical_json(right)


def test_content_hash_is_stable_for_equivalent_json() -> None:
    assert content_hash({"b": 2, "a": 1}) == content_hash({"a": 1, "b": 2})


def test_content_hash_changes_when_content_changes() -> None:
    assert content_hash("short-term rental") != content_hash("zoning")
