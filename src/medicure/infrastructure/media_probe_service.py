from pathlib import Path
from typing import Any

from pymediainfo import MediaInfo

from medicure.domain.exceptions import MediaToolError
from medicure.domain.models import TrackMetadata


class PyMediaInfoProbeService:
    """MediaInfo adapter built on top of ``pymediainfo``."""

    def inspect_tracks(self, file_path: Path) -> tuple[TrackMetadata, ...]:
        """Parse track metadata from a local media or subtitle file."""
        try:
            media_info = MediaInfo.parse(file_path)
        except (OSError, RuntimeError, ValueError) as exc:
            raise MediaToolError(
                f"MediaInfo failed to inspect {file_path}: {exc}"
            ) from exc

        tracks: list[TrackMetadata] = []
        for track in media_info.tracks:
            tracks.append(self._convert_track(track))
        return tuple(tracks)

    @staticmethod
    def _convert_track(track: Any) -> TrackMetadata:
        """Convert a ``pymediainfo.Track`` into a domain ``TrackMetadata``."""
        raw_track_id = getattr(track, "track_id", None)
        track_id = int(raw_track_id) if raw_track_id is not None else None
        raw_other_langs = getattr(track, "other_language", None) or ()
        other_languages = tuple(str(code) for code in raw_other_langs)
        return TrackMetadata(
            track_type=str(getattr(track, "track_type", "")),
            track_id=track_id,
            title=getattr(track, "title", None),
            language=getattr(track, "language", None),
            other_languages=other_languages,
        )
