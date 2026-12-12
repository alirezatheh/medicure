from collections.abc import Callable

import inject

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
from medicure.application.mediator import Mediator
from medicure.application.ports import (
    ConfigStorePort,
    MediaProbePort,
    MkvMergePort,
    TmdbPort,
)
from medicure.application.queries import (
    LoadCollectionInfoHandler,
    LoadCollectionInfoQuery,
    LoadTmdbInfoHandler,
    LoadTmdbInfoQuery,
)
from medicure.domain.services import MediaDomainService
from medicure.infrastructure.config_store_service import JsonConfigStoreService
from medicure.infrastructure.media_probe_service import PyMediaInfoProbeService
from medicure.infrastructure.mkvmerge_service import SubprocessMkvMergeService
from medicure.infrastructure.tmdb_service import HttpxTmdbService


def register_handlers(mediator: Mediator) -> None:
    """Register all CQRS command and query handlers on the mediator.

    Args:
        mediator: Mediator instance to populate.
    """
    mediator.register_command(TreatMediaCommand, TreatMediaHandler)
    mediator.register_command(TreatSubtitleCommand, TreatSubtitleHandler)
    mediator.register_command(SaveTmdbInfoCommand, SaveTmdbInfoHandler)
    mediator.register_command(
        SaveCollectionInfoCommand,
        SaveCollectionInfoHandler,
    )
    mediator.register_query(LoadTmdbInfoQuery, LoadTmdbInfoHandler)
    mediator.register_query(
        LoadCollectionInfoQuery,
        LoadCollectionInfoHandler,
    )


def _default_bindings(binder: inject.Binder) -> None:
    """Bind default production implementations for all ports and mediator."""
    mediator = Mediator()
    register_handlers(mediator)
    binder.bind(Mediator, mediator)
    binder.bind(MediaDomainService, MediaDomainService())
    binder.bind(TmdbPort, HttpxTmdbService())
    binder.bind(MediaProbePort, PyMediaInfoProbeService())
    binder.bind(MkvMergePort, SubprocessMkvMergeService())
    binder.bind(ConfigStorePort, JsonConfigStoreService())


class DIContainer:
    """Centralized dependency injection container for medicure."""

    @staticmethod
    def configure(
        custom_bindings: Callable[[inject.Binder], None] | None = None,
        *,
        clear: bool = False,
    ) -> None:
        """Configure the global ``inject`` binder."""
        if clear:
            inject.clear()
        if inject.is_configured():
            return

        def _bindings(binder: inject.Binder) -> None:
            _default_bindings(binder)
            if custom_bindings is not None:
                custom_bindings(binder)

        inject.configure(_bindings, allow_override=True)

    @classmethod
    def get_mediator(cls) -> Mediator:
        """Return the configured Mediator, initializing defaults if needed.

        Returns:
            Configured ``Mediator`` instance.
        """
        cls.configure()
        return inject.instance(Mediator)

    @staticmethod
    def reset() -> None:
        """Clear all registered bindings (used in test isolation)."""
        inject.clear()

    @staticmethod
    def is_configured() -> bool:
        """Return whether the DI container has been configured."""
        return bool(inject.is_configured())
