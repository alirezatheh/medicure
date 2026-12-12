from pathlib import Path

from medicure.application.queries import (
    LoadCollectionInfoHandler,
    LoadCollectionInfoQuery,
    LoadTmdbInfoHandler,
    LoadTmdbInfoQuery,
)
from medicure.domain.models import CollectionConfig


class _StubConfigStore:
    def save_tmdb_api_key(self, api_key: str) -> Path:
        return Path("/tmp/tmdb.json")

    def load_tmdb_api_key(self) -> str:
        return "example-tmdb-key"

    def save_collection_config(self, config: CollectionConfig) -> Path:
        return Path("/tmp/collection.json")

    def load_collection_config(self) -> CollectionConfig:
        return CollectionConfig(movies_directory=Path("/movies"))


def test_load_queries_delegate_to_config_store() -> None:
    """Verify TMDB and collection query handlers read from ConfigStorePort."""
    store = _StubConfigStore()
    assert (
        LoadTmdbInfoHandler(config_store=store).handle(LoadTmdbInfoQuery())
        == "example-tmdb-key"
    )
    assert LoadCollectionInfoHandler(config_store=store).handle(
        LoadCollectionInfoQuery()
    ) == CollectionConfig(movies_directory=Path("/movies"))
