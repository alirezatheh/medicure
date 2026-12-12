from pathlib import Path

import pytest

from medicure.domain.exceptions import ValidationError
from medicure.domain.models import DubbingSupplier, FileInfo, TrackMetadata
from medicure.domain.services import (
    COMBINED_MEDIA_SUFFIX_PATTERN,
    SUBTITLE_SUFFIX_PATTERN,
    MediaDomainService,
)


def test_escape_path_segment_and_extract_episode_number() -> None:
    """Sanitize path-unsafe characters and parse episode numbers."""
    assert MediaDomainService.escape_path_segment("A: B/C") == "A  B C"
    assert (
        MediaDomainService.extract_episode_number(Path("Peaky.Blinders.S06E04.mkv"))
        == 4
    )
    assert MediaDomainService.extract_episode_number(Path("show.s01e12.srt")) == 12
    with pytest.raises(ValidationError, match="episode number pattern"):
        MediaDomainService.extract_episode_number(Path("Peaky.Blinders.04.01.mkv"))


def test_match_movie_and_season_files_ordering_and_sub_guard() -> None:
    """Order files by pattern index and reject .sub with full information."""
    entries = [
        Path("notes.txt"),
        Path("movie.mka"),
        Path("movie.mkv"),
        Path("movie.sub"),
    ]
    matched = MediaDomainService.match_movie_files(
        entries,
        [r"\.mkv", r"\.mka"],
        file_suffix_pattern=COMBINED_MEDIA_SUFFIX_PATTERN,
    )
    assert [item.id for item in matched] == [0, 1]
    assert matched[0].path == Path("movie.mkv")

    with pytest.raises(ValidationError, match=r"\.sub suffix"):
        MediaDomainService.match_movie_files(
            entries,
            [r"\.sub"],
            file_suffix_pattern=SUBTITLE_SUFFIX_PATTERN,
            include_full_information=True,
        )

    allowed_sub = MediaDomainService.match_movie_files(
        entries,
        [r"\.sub"],
        file_suffix_pattern=SUBTITLE_SUFFIX_PATTERN,
        include_full_information=False,
    )
    assert len(allowed_sub) == 1

    season_entries = [
        Path("README.md"),
        Path("Show.S05E01.mka"),
        Path("Show.S05E01.mkv"),
        Path("Show.S05E01.sub"),
    ]
    grouped = MediaDomainService.match_season_files(
        season_entries,
        [r"\.mkv", r"\.mka"],
        file_suffix_pattern=COMBINED_MEDIA_SUFFIX_PATTERN,
    )
    assert [item.id for item in grouped[1]] == [0, 1]

    with pytest.raises(ValidationError, match=r"\.sub suffix"):
        MediaDomainService.match_season_files(
            season_entries,
            [r"\.sub"],
            file_suffix_pattern=SUBTITLE_SUFFIX_PATTERN,
            include_full_information=True,
        )


def test_resolve_tracks_and_build_mkvmerge_args() -> None:
    """Resolve video/audio/subtitle tracks immutably and build safe argv."""
    file_0 = FileInfo(path=Path("/movies/video.mkv"), id=0)
    file_1 = FileInfo(path=Path("/movies/dub.mka"), id=1)
    file_2 = FileInfo(path=Path("/movies/extra.srt"), id=2)

    tracks_0 = (
        TrackMetadata("General", None, None, None),
        TrackMetadata("Video", 1, None, None),
        TrackMetadata("Audio", 2, None, "en", ("en", "eng")),
        TrackMetadata("Text", 3, None, "en", ("en", "eng")),
    )
    tracks_1 = (TrackMetadata("Audio", 1, "TinyMoviez.co", None),)
    tracks_2 = (TrackMetadata("Text", None, None, None),)

    suppliers = (
        DubbingSupplier("original", 0, "eng", "eng", "eng"),
        DubbingSupplier("TinyMoviez", 1, "per", None, None, r"TinyMoviez\.co"),
        DubbingSupplier("TinyMoviez", 2, "per"),
    )

    resolved = MediaDomainService.resolve_tracks(
        [(file_0, tracks_0), (file_1, tracks_1), (file_2, tracks_2)],
        suppliers,
    )
    assert resolved.video_track_id == 0
    assert resolved.supplier_tracks[0].audio_track_id == 1
    assert resolved.supplier_tracks[0].subtitle_track_id == 2
    assert resolved.supplier_tracks[1].audio_track_id == 0
    assert resolved.supplier_tracks[1].subtitle_track_id is None
    assert resolved.supplier_tracks[2].audio_track_id is None
    assert resolved.supplier_tracks[2].subtitle_track_id == 0

    out_movie = Path("/out/Movie.mkv")
    argv = MediaDomainService.build_media_mkvmerge_args(
        output_path=out_movie,
        file_infos=[file_0, file_1, file_2],
        resolved=resolved,
        dubbing_suppliers=suppliers,
        video_language_code="eng",
        video_source="PSA",
        video_release_format="WEB-DL",
    )
    assert argv[:5] == [
        "mkvmerge",
        "-o",
        str(out_movie),
        "--track-order",
        "0:0,0:1,1:0,0:2,2:0",
    ]
    assert "--no-subtitles" in argv
    assert "--no-audio" in argv
    assert "--track-name" in argv
    assert "0:PSA WEB-DL" in argv
    assert "0:TinyMoviez" in argv
    assert "1:" in argv

    out_sub = Path("/out/Movie.per.mks")
    in_sub = Path("/movies/sub.srt")
    sub_argv = MediaDomainService.build_subtitle_mkvmerge_args(
        output_path=out_sub,
        input_path=in_sub,
        language_code="per",
        source="TinyMoviez",
        release_format="WEB-DL",
    )
    assert sub_argv == [
        "mkvmerge",
        "-o",
        str(out_sub),
        "--language",
        "0:per",
        "--track-name",
        "0:TinyMoviez WEB-DL",
        "--sub-charset",
        "0:WINDOWS-1256",
        "--default-track-flag",
        "0:1",
        "--forced-display-flag",
        "0:0",
        str(in_sub),
    ]


def test_resolve_tracks_edge_cases_and_match_predicates() -> None:
    """Cover missing video, duplicate suppliers, and title/lang predicates."""
    file_0 = FileInfo(path=Path("/movies/no_video.mka"), id=0)
    with pytest.raises(ValidationError, match="No video track found"):
        MediaDomainService.resolve_tracks(
            [(file_0, (TrackMetadata("Audio", 1, None, "en", ("eng",)),))],
            (DubbingSupplier("original", 0, "eng", "eng"),),
        )

    titled = TrackMetadata("Audio", 1, "Studio", "en", ("eng",))
    untitled = TrackMetadata("Audio", 2, None, None, ())
    assert MediaDomainService.track_title_matches(titled, None) is False
    assert MediaDomainService.track_title_matches(untitled, "Studio") is False
    assert MediaDomainService.track_title_matches(untitled, None) is True
    assert MediaDomainService.track_language_matches(titled, None) is False
    assert MediaDomainService.track_language_matches(untitled, "eng") is False
    assert MediaDomainService.track_language_matches(untitled, None) is True

    vfile = FileInfo(path=Path("/movies/v.mkv"), id=0)
    tracks = (
        TrackMetadata("Video", 1, None, None),
        TrackMetadata("Audio", 2, None, "es", ("spa",)),
        TrackMetadata("Audio", 3, None, "en", ("eng",)),
        TrackMetadata("Audio", 4, None, "en", ("eng",)),
    )
    resolved = MediaDomainService.resolve_tracks(
        [(vfile, tracks)],
        (
            DubbingSupplier("original", 0, "eng", "eng"),
            DubbingSupplier("backup", 0, "eng", "eng"),
        ),
    )
    assert resolved.supplier_tracks[0].audio_track_id == 2
    assert resolved.supplier_tracks[1].audio_track_id == 3
