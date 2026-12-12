from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

TResult = TypeVar("TResult")


class Command(Generic[TResult]):
    """Marker base class for CQRS write commands."""


class Query(Generic[TResult]):
    """Marker base class for CQRS read queries."""


TCommand = TypeVar("TCommand", bound=Command[Any])
TQuery = TypeVar("TQuery", bound=Query[Any])


class CommandHandler(ABC, Generic[TCommand, TResult]):
    """Abstract handler for executing a CQRS command."""

    @abstractmethod
    def handle(self, command: TCommand) -> TResult:
        """Execute the command and return its result."""
        raise NotImplementedError


class QueryHandler(ABC, Generic[TQuery, TResult]):
    """Abstract handler for executing a CQRS query."""

    @abstractmethod
    def handle(self, query: TQuery) -> TResult:
        """Execute the query and return its result."""
        raise NotImplementedError


class Mediator:
    """In-process CQRS mediator routing commands and queries to handlers."""

    def __init__(self) -> None:
        self._command_handlers: dict[
            type[Command[Any]], type[CommandHandler[Any, Any]]
        ] = {}
        self._query_handlers: dict[type[Query[Any]], type[QueryHandler[Any, Any]]] = {}

    def register_command(
        self,
        command_type: type[TCommand],
        handler_type: type[CommandHandler[TCommand, TResult]],
    ) -> None:
        """Register a command handler class for a command type.

        Args:
            command_type: Command class to route.
            handler_type: Handler class instantiated when executing.
        """
        self._command_handlers[command_type] = handler_type

    def register_query(
        self,
        query_type: type[TQuery],
        handler_type: type[QueryHandler[TQuery, TResult]],
    ) -> None:
        """Register a query handler class for a query type.

        Args:
            query_type: Query class to route.
            handler_type: Handler class instantiated when executing.
        """
        self._query_handlers[query_type] = handler_type

    def execute_command(self, command: Command[TResult]) -> TResult:
        """Dispatch a command to its registered handler.

        Args:
            command: Command payload instance.

        Returns:
            Result returned by the command handler.

        Raises:
            KeyError: If no handler is registered for the command type.
        """
        command_type = type(command)
        handler_type = self._command_handlers.get(command_type)
        if handler_type is None:
            raise KeyError(f"No command handler registered for {command_type.__name__}")
        handler = handler_type()
        result: TResult = handler.handle(command)
        return result

    def execute_query(self, query: Query[TResult]) -> TResult:
        """Dispatch a query to its registered handler.

        Args:
            query: Query payload instance.

        Returns:
            Result returned by the query handler.

        Raises:
            KeyError: If no handler is registered for the query type.
        """
        query_type = type(query)
        handler_type = self._query_handlers.get(query_type)
        if handler_type is None:
            raise KeyError(f"No query handler registered for {query_type.__name__}")
        handler = handler_type()
        result: TResult = handler.handle(query)
        return result
