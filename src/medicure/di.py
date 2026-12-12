from collections.abc import Callable

import inject

from medicure.application.ports import (
    ConfigStorePort,
    MediaProbePort,
    MkvMergePort,
    TmdbPort,
)
from medicure.domain.services import MediaDomainService
from medicure.infrastructure.config_store_service import JsonConfigStoreService
from medicure.infrastructure.media_probe_service import PyMediaInfoProbeService
from medicure.infrastructure.mkvmerge_service import SubprocessMkvMergeService
from medicure.infrastructure.tmdb_service import HttpxTmdbService


def _default_bindings(binder: inject.Binder) -> None:
    """Bind default production implementations for all ports."""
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

    @staticmethod
    def reset() -> None:
        """Clear all registered bindings (used in test isolation)."""
        inject.clear()

    @staticmethod
    def is_configured() -> bool:
        """Return whether the DI container has been configured."""
        return bool(inject.is_configured())
