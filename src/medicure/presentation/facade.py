from collections.abc import Sequence
from pathlib import Path

from medicure.application.commands import (
    TreatMediaCommand,
    TreatSubtitleCommand,
)
from medicure.application.mediator import Mediator, ensure_handlers_registered
from medicure.di import DIContainer
from medicure.domain.models import DubbingSupplier, TreatmentResult


class Medicure:
    """High-level public facade for treating movie, TV, and subtitle files.

    Attributes:
        tmdb_api_key: TMDB v3 API key used to fetch canonical metadata.
        movies_directory: Optional path to the local movies library directory.
        tvshows_directory: Optional path to the local TV shows directory.
    """

    def __init__(
        self,
        tmdb_api_key: str,
        movies_directory: Path | None = None,
        tvshows_directory: Path | None = None,
    ) -> None:
        """Initialize the Medicure facade and ensure DI bindings exist."""
        DIContainer.configure()
        self._tmdb_api_key = tmdb_api_key
        self._movies_directory = movies_directory
        self._tvshows_directory = tvshows_directory

    def treat_media(
        self,
        imdb_id: str,
        file_search_patterns: Sequence[str],
        video_language_code: str,
        video_source: str,
        video_release_format: str,
        dubbing_suppliers: Sequence[DubbingSupplier],
        season_number: int | None = None,
    ) -> TreatmentResult:
        """Rename, reorder tracks, and normalize metadata for media files.

        Args:
            imdb_id: IMDb identifier (e.g. ``"tt2442560"``).
            file_search_patterns: Regex patterns locating input files.
            video_language_code: Target 3-letter ISO 639-2 video language code.
            video_source: Video encoder or release source name.
            video_release_format: Video release format (e.g. ``"WEB-DL"``).
            dubbing_suppliers: Ordered suppliers describing tracks to include.
            season_number: Required season number when treating a TV show.

        Returns:
            ``TreatmentResult`` with paths to all generated ``.mkv`` files.
        """
        ensure_handlers_registered()
        result: TreatmentResult = Mediator.send(
            TreatMediaCommand(
                tmdb_api_key=self._tmdb_api_key,
                imdb_id=imdb_id,
                file_search_patterns=tuple(file_search_patterns),
                video_language_code=video_language_code,
                video_source=video_source,
                video_release_format=video_release_format,
                dubbing_suppliers=tuple(dubbing_suppliers),
                movies_directory=self._movies_directory,
                tvshows_directory=self._tvshows_directory,
                season_number=season_number,
            )
        )
        return result

    def treat_subtitle(
        self,
        imdb_id: str,
        file_search_patterns: Sequence[str],
        language_code: str,
        source: str | None = None,
        release_format: str | None = None,
        include_full_information: bool = False,
        season_number: int | None = None,
    ) -> TreatmentResult:
        """Rename subtitle files or wrap them into ``.mks`` containers.

        Args:
            imdb_id: IMDb identifier.
            file_search_patterns: Regex patterns locating subtitle files.
            language_code: Target 3-letter ISO 639-2 subtitle language code.
            source: Subtitle source name (required with full information).
            release_format: Synced video format (required with full info).
            include_full_information: Wrap into tagged ``.mks`` via mkvmerge.
            season_number: Required season number when treating a TV show.

        Returns:
            ``TreatmentResult`` containing paths to all output subtitle files.
        """
        ensure_handlers_registered()
        result: TreatmentResult = Mediator.send(
            TreatSubtitleCommand(
                tmdb_api_key=self._tmdb_api_key,
                imdb_id=imdb_id,
                file_search_patterns=tuple(file_search_patterns),
                language_code=language_code,
                source=source,
                release_format=release_format,
                include_full_information=include_full_information,
                movies_directory=self._movies_directory,
                tvshows_directory=self._tvshows_directory,
                season_number=season_number,
            )
        )
        return result
