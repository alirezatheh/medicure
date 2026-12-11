from collections.abc import Sequence
from pathlib import Path

from medicure.application.ports import MediaProbePort, MkvMergePort, TmdbPort
from medicure.di import DIContainer
from medicure.domain.models import (
    DubbingSupplier,
    MediaLookupResult,
    MovieInfo,
    SeasonInfo,
    TrackMetadata,
)
from medicure.presentation.facade import Medicure


class _StubTmdb:
    def find_by_imdb_id(self, *, imdb_id: str, api_key: str) -> MediaLookupResult:
        return MediaLookupResult(movie=MovieInfo("The Batman", "2022"))

    def get_season(
        self,
        *,
        tv_id: int,
        tv_name: str,
        season_number: int,
        api_key: str,
    ) -> SeasonInfo:
        raise AssertionError("not called")


class _StubProbe:
    def inspect_tracks(self, file_path: Path) -> tuple[TrackMetadata, ...]:
        return (
            TrackMetadata("Video", 1, None, None),
            TrackMetadata("Audio", 2, None, "en", ("eng",)),
        )


class _StubMkvMerge:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, argv: Sequence[str]) -> None:
        self.calls.append(list(argv))


def test_medicure_facade_delegates_media_and_subtitle_treatments(
    tmp_path: Path,
) -> None:
    """Exercise Medicure.treat_media and treat_subtitle via DI container."""
    mkv = _StubMkvMerge()
    DIContainer.configure(
        lambda binder: (
            binder.bind(TmdbPort, _StubTmdb()),
            binder.bind(MediaProbePort, _StubProbe()),
            binder.bind(MkvMergePort, mkv),
        ),
        clear=True,
    )

    movies_dir = tmp_path / "Movies"
    movie_folder = movies_dir / "The Batman - 2022"
    movie_folder.mkdir(parents=True)
    (movie_folder / "The.Batman.PSA.mkv").write_bytes(b"mkv")
    (movie_folder / "The.Batman.srt").write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nHi\n"
    )

    sample_tmdb = "sample-tmdb-value"
    medicure = Medicure(
        tmdb_api_key=sample_tmdb,
        movies_directory=movies_dir,
    )
    media_res = medicure.treat_media(
        imdb_id="tt1877830",
        file_search_patterns=["PSA"],
        video_language_code="eng",
        video_source="PSA",
        video_release_format="WEB-DL",
        dubbing_suppliers=[DubbingSupplier("original", 0, "eng", "eng")],
    )
    assert len(media_res.outputs) == 1
    assert len(mkv.calls) == 1

    sub_res = medicure.treat_subtitle(
        imdb_id="tt1877830",
        file_search_patterns=[r"\.srt"],
        language_code="per",
    )
    assert sub_res.outputs[0].exists()
