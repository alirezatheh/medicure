import inspect
from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

TRequest = TypeVar("TRequest")
TResponse = TypeVar("TResponse")
THandler = TypeVar("THandler")

__handlers__: dict[type[Any], type[Any]] = {}


class InvalidHandlerError(Exception):
    """Raised when a handler fails Mediator registration or dispatch rules."""


class HandlerNotFoundError(Exception):
    """Raised when no handler is registered for a dispatched request type."""


class InvalidRequestError(Exception):
    """Raised when ``None`` is dispatched to ``Mediator``."""


class CommandHandler(ABC, Generic[TRequest, TResponse]):
    """Abstract handler for executing a CQRS command."""

    @abstractmethod
    def handle(self, request: TRequest) -> TResponse:
        """Execute the command request and return its response."""
        raise NotImplementedError


class QueryHandler(ABC, Generic[TRequest, TResponse]):
    """Abstract handler for executing a CQRS query."""

    @abstractmethod
    def handle(self, request: TRequest) -> TResponse:
        """Execute the query request and return its response."""
        raise NotImplementedError


class Mediator:
    """In-process CQRS mediator mapping request classes to handler classes."""

    @staticmethod
    def register(handler: type[THandler]) -> type[THandler]:
        """Register a command or query handler class by its request type.

        Inspects ``handler.handle(self, request: RequestType)`` to infer
        ``RequestType`` automatically.

        Args:
            handler: Concrete handler class exposing ``handle``.

        Returns:
            The unmodified ``handler`` class so it works as a decorator.

        Raises:
            InvalidHandlerError: If ``handler`` is not a class with a
                two-parameter ``handle`` method annotated with a concrete
                request class.
        """
        if not isinstance(handler, type):
            raise InvalidHandlerError(
                f"Handler {handler!r} must be a class with a `handle` method."
            )

        handle_method = getattr(handler, "handle", None)
        if not inspect.isfunction(handle_method):
            raise InvalidHandlerError(
                f"Handler {handler.__name__} must define a `handle` method."
            )

        params = list(inspect.signature(handle_method).parameters.values())
        if len(params) != 2:
            raise InvalidHandlerError(
                f"Handler {handler.__name__}.handle must take `(self, request)`."
            )

        request_type = params[1].annotation
        if request_type is Any or not isinstance(request_type, type):
            raise InvalidHandlerError(
                f"Handler {handler.__name__}.handle request parameter must be "
                "annotated with a concrete request class."
            )

        __handlers__.setdefault(request_type, handler)
        return handler

    @staticmethod
    def _resolve_handler(request: Any) -> Any:
        if request is None:
            raise InvalidRequestError("Request must not be None.")

        request_type = type(request)
        handler_cls = __handlers__.get(request_type)
        if handler_cls is None:
            raise HandlerNotFoundError(
                f"No handler registered for request type {request_type.__name__}."
            )
        return handler_cls()

    @staticmethod
    def send(request: Any) -> Any:
        """Dispatch a request to its registered synchronous handler.

        Args:
            request: Command or query request dataclass instance.

        Returns:
            Response produced by the handler.

        Raises:
            InvalidRequestError: If ``request`` is ``None``.
            HandlerNotFoundError: If no handler is registered for ``request``.
            InvalidHandlerError: If the registered handler is asynchronous.
        """
        handler = Mediator._resolve_handler(request)
        if inspect.iscoroutinefunction(handler.handle):
            raise InvalidHandlerError(
                f"Handler {type(handler).__name__} is async; use send_async()."
            )
        return handler.handle(request)

    @staticmethod
    async def send_async(request: Any) -> Any:
        """Dispatch a request to its registered asynchronous handler.

        Args:
            request: Command or query request dataclass instance.

        Returns:
            Awaited response produced by the handler.

        Raises:
            InvalidRequestError: If ``request`` is ``None``.
            HandlerNotFoundError: If no handler is registered for ``request``.
        """
        handler = Mediator._resolve_handler(request)
        result = handler.handle(request)
        if inspect.isawaitable(result):
            return await result
        return result

    @staticmethod
    def registered_handlers() -> dict[type[Any], type[Any]]:
        """Return a shallow copy of registered request-to-handler mappings."""
        return dict(__handlers__)


def _builtin_handlers() -> tuple[tuple[type[Any], type[Any]], ...]:
    from medicure.application.commands import (
        SaveCollectionInfoCommand,
        SaveCollectionInfoHandler,
        SaveTmdbInfoCommand,
        SaveTmdbInfoHandler,
        TreatMediaCommand,
        TreatMediaHandler,
        TreatSubtitleCommand,
        TreatSubtitleHandler,
    )
    from medicure.application.queries import (
        LoadCollectionInfoHandler,
        LoadCollectionInfoQuery,
        LoadTmdbInfoHandler,
        LoadTmdbInfoQuery,
    )

    return (
        (TreatMediaCommand, TreatMediaHandler),
        (TreatSubtitleCommand, TreatSubtitleHandler),
        (SaveTmdbInfoCommand, SaveTmdbInfoHandler),
        (SaveCollectionInfoCommand, SaveCollectionInfoHandler),
        (LoadTmdbInfoQuery, LoadTmdbInfoHandler),
        (LoadCollectionInfoQuery, LoadCollectionInfoHandler),
    )


def register_handlers() -> None:
    """Register all built-in CQRS command and query handlers on Mediator."""
    for _, handler_cls in _builtin_handlers():
        Mediator.register(handler_cls)


def ensure_handlers_registered() -> None:
    """Register any missing built-in CQRS handlers on Mediator."""
    for request_cls, handler_cls in _builtin_handlers():
        if request_cls not in __handlers__:
            Mediator.register(handler_cls)
