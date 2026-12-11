import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

from medicure.domain.exceptions import ValidationError
from medicure.domain.models import (
    DubbingSupplier,
    FileInfo,
    MatchedSupplierTracks,
    ResolvedMediaTracks,
    TrackMetadata,
)

MEDIA_SUFFIX_PATTERN = r"\.(mkv|m4v|mp4|mka|mp3)$"
SUBTITLE_SUFFIX_PATTERN = r"\.(srt|mks|idx|sub)$"
COMBINED_MEDIA_SUFFIX_PATTERN = rf"({MEDIA_SUFFIX_PATTERN})|({SUBTITLE_SUFFIX_PATTERN})"
_EPISODE_NUMBER_PATTERN = re.compile(r"(?<=[eE])\d{2}")
_NONPATH_TRANSLATION = str.maketrans(":/", "  ")


class MediaDomainService:
    """Pure domain rules for filenames, track matching, and mkvmerge argv."""

    @staticmethod
    def escape_path_segment(value: str) -> str:
        """Replace path-unsafe colons and slashes with spaces."""
        return value.translate(_NONPATH_TRANSLATION)

    @staticmethod
    def extract_episode_number(file_path: Path) -> int:
        """Extract a two-digit episode number following ``E`` or ``e``."""
        match = _EPISODE_NUMBER_PATTERN.search(file_path.name)
        if match is not None:
            return int(match.group())
        raise ValidationError("File name did not match with episode number pattern.")

    @staticmethod
    def match_movie_files(
        entries: Iterable[Path],
        file_search_patterns: Sequence[str],
        *,
        file_suffix_pattern: str,
        include_full_information: bool = True,
    ) -> list[FileInfo]:
        """Match and order candidate movie files by search pattern index."""
        matched: list[FileInfo] = []
        for entry in entries:
            if re.search(file_suffix_pattern, entry.suffix) is None:
                continue
            for index, pattern in enumerate(file_search_patterns):
                if re.search(pattern, str(entry)) is None:
                    continue
                if include_full_information and entry.suffix == ".sub":
                    raise ValidationError(
                        "Files with .sub suffix do not contain any information."
                    )
                matched.append(FileInfo(path=entry, id=index))
                break
        matched.sort(key=lambda item: item.id)
        return matched

    @classmethod
    def match_season_files(
        cls,
        entries: Iterable[Path],
        file_search_patterns: Sequence[str],
        *,
        file_suffix_pattern: str,
        include_full_information: bool = True,
    ) -> dict[int, list[FileInfo]]:
        """Group and order candidate TV season files by episode number."""
        grouped: dict[int, list[FileInfo]] = defaultdict(list)
        for entry in entries:
            if re.search(file_suffix_pattern, entry.suffix) is None:
                continue
            episode_number = cls.extract_episode_number(entry)
            for index, pattern in enumerate(file_search_patterns):
                if re.search(pattern, str(entry)) is None:
                    continue
                if include_full_information and entry.suffix == ".sub":
                    raise ValidationError(
                        "Files with .sub suffix do not contain any information."
                    )
                grouped[episode_number].append(FileInfo(path=entry, id=index))
                break
        for file_infos in grouped.values():
            file_infos.sort(key=lambda item: item.id)
        return dict(grouped)

    @classmethod
    def resolve_tracks(
        cls,
        files_tracks: Sequence[tuple[FileInfo, Sequence[TrackMetadata]]],
        dubbing_suppliers: Sequence[DubbingSupplier],
    ) -> ResolvedMediaTracks:
        """Match video, audio, and subtitle track indices without mutation."""
        video_track_id: int | None = None
        audio_ids: list[int | None] = [None] * len(dubbing_suppliers)
        subtitle_ids: list[int | None] = [None] * len(dubbing_suppliers)

        for file_info, tracks in files_tracks:
            for track in tracks:
                if file_info.id == 0 and track.track_type == "Video":
                    video_track_id = (track.track_id or 1) - 1
                    continue
                if track.track_type == "Audio":
                    cls._match_supplier_track(
                        file_info=file_info,
                        track=track,
                        suppliers=dubbing_suppliers,
                        assigned=audio_ids,
                        kind="audio",
                    )
                elif track.track_type == "Text":
                    cls._match_supplier_track(
                        file_info=file_info,
                        track=track,
                        suppliers=dubbing_suppliers,
                        assigned=subtitle_ids,
                        kind="subtitle",
                    )

        if video_track_id is None:
            raise ValidationError("No video track found in primary media file.")

        matched = tuple(
            MatchedSupplierTracks(
                audio_track_id=audio_ids[idx],
                subtitle_track_id=subtitle_ids[idx],
            )
            for idx in range(len(dubbing_suppliers))
        )
        return ResolvedMediaTracks(
            video_track_id=video_track_id,
            supplier_tracks=matched,
        )

    @classmethod
    def _match_supplier_track(
        cls,
        *,
        file_info: FileInfo,
        track: TrackMetadata,
        suppliers: Sequence[DubbingSupplier],
        assigned: list[int | None],
        kind: str,
    ) -> None:
        """Assign a track index to the first matching unmatched supplier."""
        for idx, supplier in enumerate(suppliers):
            if assigned[idx] is not None or supplier.file_id != file_info.id:
                continue
            pattern = (
                supplier.audio_search_pattern
                if kind == "audio"
                else supplier.subtitle_search_pattern
            )
            lang_code = (
                supplier.audio_language_code
                if kind == "audio"
                else supplier.subtitle_language_code
            )
            if cls.track_title_matches(track, pattern) and cls.track_language_matches(
                track, lang_code
            ):
                assigned[idx] = (track.track_id or 1) - 1
                return

    @staticmethod
    def track_title_matches(
        track: TrackMetadata,
        pattern: str | None,
    ) -> bool:
        """Return whether a track title matches an optional regex pattern."""
        if pattern is None and track.title is None:
            return True
        if pattern is None or track.title is None:
            return False
        return re.search(pattern, track.title) is not None

    @staticmethod
    def track_language_matches(
        track: TrackMetadata,
        language_code: str | None,
    ) -> bool:
        """Return whether a track language matches an optional ISO code."""
        if language_code is None and track.language is None:
            return True
        if language_code is None or track.language is None:
            return False
        return language_code in track.other_languages

    @classmethod
    def build_media_mkvmerge_args(
        cls,
        *,
        output_path: Path,
        file_infos: Sequence[FileInfo],
        resolved: ResolvedMediaTracks,
        dubbing_suppliers: Sequence[DubbingSupplier],
        video_language_code: str,
        video_source: str,
        video_release_format: str,
    ) -> list[str]:
        """Build a shell-safe ``mkvmerge`` argv vector for media muxing."""
        primary_name = dubbing_suppliers[0].name if dubbing_suppliers else ""
        track_order = cls._build_track_order(resolved, dubbing_suppliers)
        argv: list[str] = [
            "mkvmerge",
            "-o",
            str(output_path),
            "--track-order",
            track_order,
        ]

        for file_info in file_infos:
            audio_ids: list[int] = []
            subtitle_ids: list[int] = []

            if file_info.id == 0:
                vid = resolved.video_track_id
                argv.extend(
                    [
                        "--language",
                        f"{vid}:{video_language_code}",
                        "--default-track-flag",
                        f"{vid}:1",
                        "--forced-display-flag",
                        f"{vid}:0",
                        "--track-name",
                        f"{vid}:{video_source} {video_release_format}",
                    ]
                )

            for supplier, matched in zip(dubbing_suppliers, resolved.supplier_tracks):
                if supplier.file_id != file_info.id:
                    continue
                is_primary = supplier.name == primary_name
                if matched.audio_track_id is not None:
                    cls._append_track_flags(
                        argv=argv,
                        track_id=matched.audio_track_id,
                        language_code=supplier.correct_language_code,
                        track_name="" if is_primary else supplier.name,
                        is_default=is_primary,
                    )
                    audio_ids.append(matched.audio_track_id)
                if matched.subtitle_track_id is not None:
                    cls._append_track_flags(
                        argv=argv,
                        track_id=matched.subtitle_track_id,
                        language_code=supplier.correct_language_code,
                        track_name="" if is_primary else supplier.name,
                        is_default=False,
                    )
                    subtitle_ids.append(matched.subtitle_track_id)

            if audio_ids:
                argv.extend(["--audio-tracks", ",".join(str(t) for t in audio_ids)])
            else:
                argv.append("--no-audio")

            if subtitle_ids:
                argv.extend(
                    [
                        "--subtitle-tracks",
                        ",".join(str(t) for t in subtitle_ids),
                    ]
                )
            else:
                argv.append("--no-subtitles")

            argv.append(str(file_info.path))

        return argv

    @staticmethod
    def _build_track_order(
        resolved: ResolvedMediaTracks,
        dubbing_suppliers: Sequence[DubbingSupplier],
    ) -> str:
        """Build the comma-separated ``file:track`` ordering argument."""
        entries = [f"0:{resolved.video_track_id}"]
        for supplier, matched in zip(dubbing_suppliers, resolved.supplier_tracks):
            if matched.audio_track_id is not None:
                entries.append(f"{supplier.file_id}:{matched.audio_track_id}")
        for supplier, matched in zip(dubbing_suppliers, resolved.supplier_tracks):
            if matched.subtitle_track_id is not None:
                entries.append(f"{supplier.file_id}:{matched.subtitle_track_id}")
        return ",".join(entries)

    @staticmethod
    def _append_track_flags(
        *,
        argv: list[str],
        track_id: int,
        language_code: str,
        track_name: str,
        is_default: bool,
    ) -> None:
        """Append language, default/forced flags, and track name arguments."""
        argv.extend(
            [
                "--language",
                f"{track_id}:{language_code}",
                "--default-track-flag",
                f"{track_id}:{1 if is_default else 0}",
                "--forced-display-flag",
                f"{track_id}:0",
                "--track-name",
                f"{track_id}:{track_name}",
            ]
        )

    @staticmethod
    def build_subtitle_mkvmerge_args(
        *,
        output_path: Path,
        input_path: Path,
        language_code: str,
        source: str,
        release_format: str,
    ) -> list[str]:
        """Build a shell-safe ``mkvmerge`` argv vector for ``.mks`` output."""
        return [
            "mkvmerge",
            "-o",
            str(output_path),
            "--language",
            f"0:{language_code}",
            "--track-name",
            f"0:{source} {release_format}",
            "--sub-charset",
            "0:WINDOWS-1256",
            "--default-track-flag",
            "0:1",
            "--forced-display-flag",
            "0:0",
            str(input_path),
        ]
