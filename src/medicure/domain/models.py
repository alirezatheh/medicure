from dataclasses import MISSING, dataclass, fields
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DubbingSupplier:
    """Represents a dubbing or original audio/subtitle supplier.

    Attributes:
        name: Supplier display name (use ``"original"`` for the primary audio).
        file_id: Index of the matched file containing the supplier's tracks.
        correct_language_code: Target ISO 639-2 three-letter language code.
        audio_language_code: Existing ISO 639-2 code used to match audio.
        subtitle_language_code: Existing ISO 639-2 code used to match text.
        audio_search_pattern: Regex matched against the audio track title.
        subtitle_search_pattern: Regex matched against the subtitle title.
    """

    name: str
    file_id: int
    correct_language_code: str
    audio_language_code: str | None = None
    subtitle_language_code: str | None = None
    audio_search_pattern: str | None = None
    subtitle_search_pattern: str | None = None

    def to_list(self) -> list[Any]:
        """Convert to a minimal positional list for CLI serialization."""
        values: list[Any] = []
        last_index = 0
        all_fields = fields(self)
        for index, field in enumerate(all_fields):
            field_value = getattr(self, field.name)
            if field.default is MISSING:
                values.append(field_value)
                last_index = index
            elif field_value != field.default:
                for skipped in all_fields[last_index + 1 : index]:
                    values.append(getattr(self, skipped.name))
                values.append(field_value)
                last_index = index
        return values

    def to_dict(self) -> dict[str, Any]:
        """Convert non-default fields to a dictionary for CLI serialization."""
        return {
            field.name: getattr(self, field.name)
            for field in fields(self)
            if getattr(self, field.name) != field.default
        }


@dataclass(frozen=True)
class FileInfo:
    """Represents a matched input file paired with its pattern index."""

    path: Path
    id: int


@dataclass(frozen=True)
class TrackMetadata:
    """Normalized metadata for a single track reported by MediaInfo."""

    track_type: str
    track_id: int | None
    title: str | None
    language: str | None
    other_languages: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchedSupplierTracks:
    """Zero-based mkvmerge track indices resolved for a single supplier."""

    audio_track_id: int | None = None
    subtitle_track_id: int | None = None


@dataclass(frozen=True)
class ResolvedMediaTracks:
    """Resolved video and per-supplier audio/subtitle track assignments."""

    video_track_id: int
    supplier_tracks: tuple[MatchedSupplierTracks, ...]


@dataclass(frozen=True)
class MovieInfo:
    """Canonical movie metadata fetched from TMDB."""

    title: str
    release_year: str

    @property
    def formatted_name(self) -> str:
        """Return the canonical ``<Title> - <Year>`` library directory name."""
        return f"{self.title} - {self.release_year}"


@dataclass(frozen=True)
class EpisodeInfo:
    """Canonical episode number and sanitized title fetched from TMDB."""

    episode_number: int
    name: str


@dataclass(frozen=True)
class SeasonInfo:
    """Canonical TV season metadata fetched from TMDB."""

    show_name: str
    season_number: int
    season_name: str
    episodes: tuple[EpisodeInfo, ...]


@dataclass(frozen=True)
class MediaLookupResult:
    """Result of looking up an IMDb identifier on TMDB."""

    movie: MovieInfo | None = None
    tv_id: int | None = None
    tv_name: str | None = None


@dataclass(frozen=True)
class CollectionConfig:
    """Saved local paths to the user's movies and TV shows libraries."""

    movies_directory: Path | None = None
    tvshows_directory: Path | None = None


@dataclass(frozen=True)
class TreatmentResult:
    """Summary of treated output files created by a medicure command."""

    outputs: tuple[Path, ...]
