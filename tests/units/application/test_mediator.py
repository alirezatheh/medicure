from dataclasses import dataclass

import pytest

from medicure.application.mediator import (
    Command,
    CommandHandler,
    Mediator,
    Query,
    QueryHandler,
)


@dataclass(frozen=True)
class _EchoCommand(Command[str]):
    message: str


class _EchoCommandHandler(CommandHandler[_EchoCommand, str]):
    def handle(self, command: _EchoCommand) -> str:
        return f"cmd:{command.message}"


@dataclass(frozen=True)
class _EchoQuery(Query[int]):
    value: int


class _EchoQueryHandler(QueryHandler[_EchoQuery, int]):
    def handle(self, query: _EchoQuery) -> int:
        return query.value * 2


def test_mediator_dispatches_registered_commands_and_queries() -> None:
    """Verify Mediator routes registered commands and queries to handlers."""
    mediator = Mediator()
    mediator.register_command(_EchoCommand, _EchoCommandHandler)
    mediator.register_query(_EchoQuery, _EchoQueryHandler)

    assert mediator.execute_command(_EchoCommand("ok")) == "cmd:ok"
    assert mediator.execute_query(_EchoQuery(21)) == 42


def test_mediator_raises_key_error_for_unregistered_handlers() -> None:
    """Verify Mediator raises KeyError when a handler is not registered."""
    mediator = Mediator()

    with pytest.raises(KeyError, match="_EchoCommand"):
        mediator.execute_command(_EchoCommand("missing"))

    with pytest.raises(KeyError, match="_EchoQuery"):
        mediator.execute_query(_EchoQuery(1))
