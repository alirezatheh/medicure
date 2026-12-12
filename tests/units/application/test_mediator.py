import asyncio
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any

import pytest

from medicure.application import mediator as mediator_module
from medicure.application.mediator import (
    CommandHandler,
    HandlerNotFoundError,
    InvalidHandlerError,
    InvalidRequestError,
    Mediator,
    QueryHandler,
    ensure_handlers_registered,
    register_handlers,
)


@dataclass(frozen=True)
class _EchoRequest:
    message: str


@dataclass(frozen=True)
class _CountRequest:
    value: int


@dataclass(frozen=True)
class _UnknownRequest:
    pass


@pytest.fixture(autouse=True)
def _restore_handlers() -> Generator[None, None, None]:
    snapshot = dict(mediator_module.__handlers__)
    yield
    mediator_module.__handlers__.clear()
    mediator_module.__handlers__.update(snapshot)


def test_mediator_registration_and_dispatch() -> None:
    """Verify @Mediator.register, Mediator.send, and Mediator.send_async."""

    @Mediator.register
    class _EchoHandler(CommandHandler[_EchoRequest, str]):
        def handle(self, request: _EchoRequest) -> str:
            return f"cmd:{request.message}"

    @Mediator.register
    class _DuplicateHandler(CommandHandler[_EchoRequest, str]):
        def handle(self, request: _EchoRequest) -> str:
            return "ignored"

    @Mediator.register
    class _AsyncCountHandler(QueryHandler[_CountRequest, Any]):
        async def handle(self, request: _CountRequest) -> int:
            return request.value * 2

    assert Mediator.registered_handlers()[_EchoRequest] is _EchoHandler
    assert _DuplicateHandler is not _EchoHandler
    assert Mediator.send(_EchoRequest("ok")) == "cmd:ok"
    assert asyncio.run(Mediator.send_async(_EchoRequest("ok"))) == "cmd:ok"
    assert asyncio.run(Mediator.send_async(_CountRequest(21))) == 42
    with pytest.raises(InvalidHandlerError):
        Mediator.send(_CountRequest(1))


def test_mediator_validation_and_builtin_registration() -> None:
    """Verify validation errors and built-in handler re-registration."""
    with pytest.raises(InvalidHandlerError):
        Mediator.register("not-a-class")  # type: ignore[type-var]

    class _MissingHandle:
        pass

    class _NonFuncHandle:
        handle = 123

    class _WrongArity:
        def handle(self) -> None:
            return None

    class _UntypedRequest:
        def handle(self, request: Any) -> None:
            del request

    for bad in (_MissingHandle, _NonFuncHandle, _WrongArity, _UntypedRequest):
        with pytest.raises(InvalidHandlerError):
            Mediator.register(bad)

    with pytest.raises(InvalidRequestError):
        Mediator.send(None)
    with pytest.raises(HandlerNotFoundError):
        Mediator.send(_UnknownRequest())

    mediator_module.__handlers__.clear()
    ensure_handlers_registered()
    assert len(Mediator.registered_handlers()) == 6
    register_handlers()
    ensure_handlers_registered()
    assert len(Mediator.registered_handlers()) == 6
