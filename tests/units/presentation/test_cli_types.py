import pytest
import typer

from medicure.domain.models import DubbingSupplier
from medicure.presentation.cli_types import parse_data_list, parse_string_list


def test_parse_string_list_valid_and_invalid() -> None:
    """Parse JSON string lists, bytes, lists, and reject invalid inputs."""
    assert parse_string_list(["a"]) == ["a"]
    assert parse_string_list(b'["PSA"]') == ["PSA"]
    assert parse_string_list("['PSA', 'EVO']") == ["PSA", "EVO"]

    with pytest.raises(typer.BadParameter, match="Bad JSON value"):
        parse_string_list("{not-json")
    with pytest.raises(typer.BadParameter, match="not a JSON list"):
        parse_string_list("{}")
    with pytest.raises(typer.BadParameter, match="must be strings"):
        parse_string_list("[1, 2]")


def test_parse_data_list_valid_and_invalid() -> None:
    """Parse list-of-lists, list-of-dicts, instances, and error paths."""
    ds = DubbingSupplier("original", 0, "eng")
    assert parse_data_list([ds], DubbingSupplier) == [ds]
    assert parse_data_list('[["original", 0, "eng"]]', DubbingSupplier) == [ds]
    assert parse_data_list(
        '[{"name": "original", "file_id": 0, "correct_language_code": "eng"}]',
        DubbingSupplier,
    ) == [ds]

    with pytest.raises(typer.BadParameter, match="JSON list or JSON object"):
        parse_data_list("[123]", DubbingSupplier)
    with pytest.raises(typer.BadParameter, match="Invalid DubbingSupplier"):
        parse_data_list('[["only-name"]]', DubbingSupplier)
