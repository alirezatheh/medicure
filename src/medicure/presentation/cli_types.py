import json
from typing import Any, TypeVar

import typer

T = TypeVar("T")


def _parse_json_list(value: str | bytes | list[Any], param_hint: str) -> list[Any]:
    """Parse a JSON list (allowing single quotes) or raise BadParameter."""
    if isinstance(value, list):
        return value
    raw = value.decode("utf-8") if isinstance(value, bytes) else str(value)
    try:
        parsed = json.loads(raw.replace("'", '"'))
    except json.JSONDecodeError as exc:
        raise typer.BadParameter(
            f"Bad JSON value: {exc}",
            param_hint=param_hint,
        ) from exc
    if not isinstance(parsed, list):
        raise typer.BadParameter(
            f"Bad JSON value: {raw!r} is not a JSON list.",
            param_hint=param_hint,
        )
    return parsed


def parse_string_list(
    value: str | bytes | list[str],
    *,
    param_hint: str = "FILE_SEARCH_PATTERNS",
) -> list[str]:
    """Parse a JSON list argument into a list of strings."""
    parsed = _parse_json_list(value, param_hint=param_hint)
    if not all(isinstance(item, str) for item in parsed):
        raise typer.BadParameter(
            "Bad JSON value: all list items must be strings.",
            param_hint=param_hint,
        )
    return [str(item) for item in parsed]


def parse_data_list(
    value: str | bytes | list[Any],
    dataclass_type: type[T],
    *,
    param_hint: str = "DUBBING_SUPPLIERS",
) -> list[T]:
    """Parse a JSON list of lists or dicts into dataclass instances."""
    parsed = _parse_json_list(value, param_hint=param_hint)
    results: list[T] = []
    for item in parsed:
        if isinstance(item, dataclass_type):
            results.append(item)
            continue
        try:
            if isinstance(item, list):
                results.append(dataclass_type(*item))
            elif isinstance(item, dict):
                results.append(dataclass_type(**item))
            else:
                raise typer.BadParameter(
                    "Each item must be a JSON list or JSON object.",
                    param_hint=param_hint,
                )
        except TypeError as exc:
            raise typer.BadParameter(
                f"Invalid {dataclass_type.__name__} entry: {exc}",
                param_hint=param_hint,
            ) from exc
    return results
