from dataclasses import dataclass

import inject

from medicure.application.mediator import Mediator, QueryHandler
from medicure.application.ports import ConfigStorePort
from medicure.domain.models import CollectionConfig


@dataclass(frozen=True)
class LoadTmdbInfoQuery:
    """Query to retrieve the saved TMDB API key."""


@Mediator.register
class LoadTmdbInfoHandler(QueryHandler[LoadTmdbInfoQuery, str]):
    """Load persisted TMDB credentials from the configuration store."""

    @inject.autoparams()
    def __init__(self, config_store: ConfigStorePort) -> None:
        self._config_store = config_store

    def handle(self, query: LoadTmdbInfoQuery) -> str:
        """Return the saved TMDB API key."""
        del query
        return self._config_store.load_tmdb_api_key()


@dataclass(frozen=True)
class LoadCollectionInfoQuery:
    """Query to retrieve the saved media library directories."""


@Mediator.register
class LoadCollectionInfoHandler(
    QueryHandler[LoadCollectionInfoQuery, CollectionConfig]
):
    """Load persisted library directories from the configuration store."""

    @inject.autoparams()
    def __init__(self, config_store: ConfigStorePort) -> None:
        self._config_store = config_store

    def handle(self, query: LoadCollectionInfoQuery) -> CollectionConfig:
        """Return the saved movies and TV shows directories."""
        del query
        return self._config_store.load_collection_config()
