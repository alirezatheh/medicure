from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from medicure.domain.models import (
    CollectionConfig,
    MediaLookupResult,
    SeasonInfo,
    TrackMetadata,
)


class TmdbPort(Protocol):
    """Port for fetching canonical movie and TV show metadata from TMDB."""

    def find_by_imdb_id(
        self,
        *,
        imdb_id: str,
        api_key: str,
    ) -> MediaLookupResult:
        """Look up a movie or TV show by IMDb identifier."""
        ...

    def get_season(
        self,
        *,
        tv_id: int,
        tv_name: str,
        season_number: int,
        api_key: str,
    ) -> SeasonInfo:
        """Fetch canonical season name and episodes for a TV show."""
        ...


class MediaProbePort(Protocol):
    """Port for extracting track metadata from media and subtitle files."""

    def inspect_tracks(self, file_path: Path) -> tuple[TrackMetadata, ...]:
        """Parse and return normalized tracks for a local file."""
        ...


class MkvMergePort(Protocol):
    """Port for executing ``mkvmerge`` with a pre-built argument vector."""

    def run(self, argv: Sequence[str]) -> None:
        """Execute ``mkvmerge`` with the provided arguments."""
        ...


class ConfigStorePort(Protocol):
    """Port for persisting and loading CLI configuration on disk."""

    def save_tmdb_api_key(self, api_key: str) -> Path:
        """Persist the TMDB API key and return the saved file path."""
        ...

    def load_tmdb_api_key(self) -> str:
        """Load the persisted TMDB API key."""
        ...

    def save_collection_config(self, config: CollectionConfig) -> Path:
        """Persist movies and TV shows library directories."""
        ...

    def load_collection_config(self) -> CollectionConfig:
        """Load the persisted library directories."""
        ...
