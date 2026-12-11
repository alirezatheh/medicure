from collections.abc import Sequence
from pathlib import Path

import pytest

from medicure.application.commands import (
    SaveCollectionInfoCommand,
    SaveCollectionInfoHandler,
    SaveTmdbInfoCommand,
    SaveTmdbInfoHandler,
    TreatMediaCommand,
    TreatMediaHandler,
    TreatSubtitleCommand,
    TreatSubtitleHandler,
)
from medicure.domain.exceptions import TmdbError, ValidationError
from medicure.domain.models import (
    CollectionConfig,
    DubbingSupplier,
    EpisodeInfo,
    MediaLookupResult,
    MovieInfo,
    SeasonInfo,
    TrackMetadata,
)
from medicure.domain.services import MediaDomainService

_SAMPLE_TMDB = "sample-tmdb-value"


class _FakeTmdb:
    def __init__(
        self, lookup: MediaLookupResult, season: SeasonInfo | None = None
    ) -> None:
        self._lookup = lookup
        self._season = season

    def find_by_imdb_id(self, *, imdb_id: str, api_key: str) -> MediaLookupResult:
        return self._lookup

    def get_season(
        self,
        *,
        tv_id: int,
        tv_name: str,
        season_number: int,
        api_key: str,
    ) -> SeasonInfo:
        assert self._season is not None
        return self._season


class _FakeProbe:
    def inspect_tracks(self, file_path: Path) -> tuple[TrackMetadata, ...]:
        return (
            TrackMetadata("Video", 1, None, None),
            TrackMetadata("Audio", 2, None, "en", ("eng",)),
            TrackMetadata("Text", 3, None, "en", ("eng",)),
        )


class _RecordingMkvMerge:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, argv: Sequence[str]) -> None:
        self.calls.append(list(argv))


class _FakeConfigStore:
    def __init__(self) -> None:
        self.saved_key: str | None = None
        self.saved_collection: CollectionConfig | None = None

    def save_tmdb_api_key(self, api_key: str) -> Path:
        self.saved_key = api_key
        return Path("/tmp/tmdb_info.json")

    def load_tmdb_api_key(self) -> str:
        return self.saved_key or ""

    def save_collection_config(self, config: CollectionConfig) -> Path:
        self.saved_collection = config
        return Path("/tmp/collection_info.json")

    def load_collection_config(self) -> CollectionConfig:
        return self.saved_collection or CollectionConfig()


def test_treat_media_movie_and_tv_season(tmp_path: Path) -> None:
    """Treat movie and TV season media files and verify mkvmerge calls."""
    movies_dir = tmp_path / "Movies"
    movie_folder = movies_dir / "The Batman - 2022"
    movie_folder.mkdir(parents=True)
    (movie_folder / "The.Batman.2022.PSA.mkv").write_bytes(b"mkv")

    mkv = _RecordingMkvMerge()
    handler = TreatMediaHandler(
        tmdb=_FakeTmdb(MediaLookupResult(movie=MovieInfo("The Batman", "2022"))),
        media_probe=_FakeProbe(),
        mkvmerge=mkv,
        domain=MediaDomainService(),
    )
    suppliers = (DubbingSupplier("original", 0, "eng", "eng", "eng"),)
    res = handler.handle(
        TreatMediaCommand(
            tmdb_api_key=_SAMPLE_TMDB,
            imdb_id="tt1877830",
            file_search_patterns=("PSA",),
            video_language_code="eng",
            video_source="PSA",
            video_release_format="WEB-DL",
            dubbing_suppliers=suppliers,
            movies_directory=movies_dir,
        )
    )
    assert res.outputs == (
        movies_dir / "The Batman - 2022 Edited" / "The Batman - 2022.mkv",
    )
    assert len(mkv.calls) == 1

    tv_dir = tmp_path / "TV Shows"
    season_dir = tv_dir / "Peaky Blinders" / "Series 6"
    season_dir.mkdir(parents=True)
    (season_dir / "Peaky.Blinders.S06E01.PSA.mkv").write_bytes(b"mkv")

    season = SeasonInfo(
        show_name="Peaky Blinders",
        season_number=6,
        season_name="Series 6",
        episodes=(
            EpisodeInfo(1, "Black Day"),
            EpisodeInfo(2, "Black Shirt"),
        ),
    )
    mkv_tv = _RecordingMkvMerge()
    tv_handler = TreatMediaHandler(
        tmdb=_FakeTmdb(
            MediaLookupResult(tv_id=60574, tv_name="Peaky Blinders"),
            season=season,
        ),
        media_probe=_FakeProbe(),
        mkvmerge=mkv_tv,
        domain=MediaDomainService(),
    )
    tv_res = tv_handler.handle(
        TreatMediaCommand(
            tmdb_api_key=_SAMPLE_TMDB,
            imdb_id="tt2442560",
            file_search_patterns=("PSA",),
            video_language_code="eng",
            video_source="PSA",
            video_release_format="WEB-DL",
            dubbing_suppliers=suppliers,
            tvshows_directory=tv_dir,
            season_number=6,
        )
    )
    assert tv_res.outputs == (
        tv_dir
        / "Peaky Blinders"
        / "Series 6 Edited"
        / "Peaky Blinders - S06E01 - Black Day.mkv",
    )
    assert len(mkv_tv.calls) == 1


def test_treat_media_validation_and_not_found_errors(tmp_path: Path) -> None:
    """Raise typed errors on missing dirs, season, files, or TMDB lookup."""
    base_kwargs = dict(
        tmdb_api_key=_SAMPLE_TMDB,
        imdb_id="tt0000000",
        file_search_patterns=("PSA",),
        video_language_code="eng",
        video_source="PSA",
        video_release_format="WEB-DL",
        dubbing_suppliers=(),
    )

    empty_handler = TreatMediaHandler(
        tmdb=_FakeTmdb(MediaLookupResult()),
        media_probe=_FakeProbe(),
        mkvmerge=_RecordingMkvMerge(),
        domain=MediaDomainService(),
    )
    with pytest.raises(TmdbError, match="No movie or TV show"):
        empty_handler.handle(TreatMediaCommand(**base_kwargs))

    movie_handler = TreatMediaHandler(
        tmdb=_FakeTmdb(MediaLookupResult(movie=MovieInfo("The Batman", "2022"))),
        media_probe=_FakeProbe(),
        mkvmerge=_RecordingMkvMerge(),
        domain=MediaDomainService(),
    )
    with pytest.raises(ValidationError, match="Movies directory"):
        movie_handler.handle(TreatMediaCommand(**base_kwargs))

    empty_movie_dir = tmp_path / "Movies" / "The Batman - 2022"
    empty_movie_dir.mkdir(parents=True)
    with pytest.raises(ValidationError, match="No matching media files"):
        movie_handler.handle(
            TreatMediaCommand(**base_kwargs, movies_directory=tmp_path / "Movies")
        )

    tv_handler = TreatMediaHandler(
        tmdb=_FakeTmdb(MediaLookupResult(tv_id=60574, tv_name="Peaky Blinders")),
        media_probe=_FakeProbe(),
        mkvmerge=_RecordingMkvMerge(),
        domain=MediaDomainService(),
    )
    with pytest.raises(ValidationError, match="TV shows directory"):
        tv_handler.handle(TreatMediaCommand(**base_kwargs))
    with pytest.raises(ValidationError, match="season_number"):
        tv_handler.handle(TreatMediaCommand(**base_kwargs, tvshows_directory=tmp_path))


def test_treat_subtitle_movie_tv_copy_mks_and_errors(tmp_path: Path) -> None:
    """Cover movie and TV subtitles in both copy and .mks modes plus errors."""
    movies_dir = tmp_path / "Movies"
    movie_dir = movies_dir / "The Batman - 2022"
    movie_dir.mkdir(parents=True)
    (movie_dir / "sub.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\nHi\n")

    mkv = _RecordingMkvMerge()
    movie_handler = TreatSubtitleHandler(
        tmdb=_FakeTmdb(MediaLookupResult(movie=MovieInfo("The Batman", "2022"))),
        mkvmerge=mkv,
        domain=MediaDomainService(),
    )

    with pytest.raises(ValidationError, match="source"):
        movie_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt1877830",
                file_search_patterns=(r"\.srt",),
                language_code="per",
                include_full_information=True,
                movies_directory=movies_dir,
            )
        )

    copy_res = movie_handler.handle(
        TreatSubtitleCommand(
            tmdb_api_key=_SAMPLE_TMDB,
            imdb_id="tt1877830",
            file_search_patterns=(r"\.srt",),
            language_code="per",
            include_full_information=False,
            movies_directory=movies_dir,
        )
    )
    assert copy_res.outputs[0].exists()
    assert copy_res.outputs[0].name == "The Batman - 2022.per.srt"

    mks_res = movie_handler.handle(
        TreatSubtitleCommand(
            tmdb_api_key=_SAMPLE_TMDB,
            imdb_id="tt1877830",
            file_search_patterns=(r"\.srt",),
            language_code="per",
            source="TinyMoviez",
            release_format="WEB-DL",
            include_full_information=True,
            movies_directory=movies_dir,
        )
    )
    assert mks_res.outputs[0].name == "The Batman - 2022.per.mks"
    assert len(mkv.calls) == 1

    with pytest.raises(ValidationError, match="Movies directory"):
        movie_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt1877830",
                file_search_patterns=(r"\.srt",),
                language_code="per",
            )
        )

    with pytest.raises(ValidationError, match="No matching subtitle files"):
        movie_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt1877830",
                file_search_patterns=("NO_MATCH",),
                language_code="per",
                movies_directory=movies_dir,
            )
        )

    empty_handler = TreatSubtitleHandler(
        tmdb=_FakeTmdb(MediaLookupResult()),
        mkvmerge=mkv,
        domain=MediaDomainService(),
    )
    with pytest.raises(TmdbError, match="No movie or TV show"):
        empty_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt0000000",
                file_search_patterns=(r"\.srt",),
                language_code="per",
            )
        )

    tv_dir = tmp_path / "TV Shows"
    season_dir = tv_dir / "Peaky Blinders" / "Series 5"
    season_dir.mkdir(parents=True)
    (season_dir / "Peaky.S05E01.srt").write_text("sub\n")
    season = SeasonInfo(
        show_name="Peaky Blinders",
        season_number=5,
        season_name="Series 5",
        episodes=(EpisodeInfo(1, "Black Tuesday"), EpisodeInfo(2, "Black Cats")),
    )
    tv_handler = TreatSubtitleHandler(
        tmdb=_FakeTmdb(
            MediaLookupResult(tv_id=60574, tv_name="Peaky Blinders"),
            season=season,
        ),
        mkvmerge=mkv,
        domain=MediaDomainService(),
    )
    with pytest.raises(ValidationError, match="TV shows directory"):
        tv_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt2442560",
                file_search_patterns=(r"\.srt",),
                language_code="per",
            )
        )
    with pytest.raises(ValidationError, match="season_number"):
        tv_handler.handle(
            TreatSubtitleCommand(
                tmdb_api_key=_SAMPLE_TMDB,
                imdb_id="tt2442560",
                file_search_patterns=(r"\.srt",),
                language_code="per",
                tvshows_directory=tv_dir,
            )
        )
    tv_sub_res = tv_handler.handle(
        TreatSubtitleCommand(
            tmdb_api_key=_SAMPLE_TMDB,
            imdb_id="tt2442560",
            file_search_patterns=(r"\.srt",),
            language_code="per",
            tvshows_directory=tv_dir,
            season_number=5,
        )
    )
    assert len(tv_sub_res.outputs) == 1
    assert tv_sub_res.outputs[0].exists()


def test_save_config_handlers_validate_and_persist(tmp_path: Path) -> None:
    """Validate non-empty TMDB key and at least one collection directory."""
    store = _FakeConfigStore()
    tmdb_handler = SaveTmdbInfoHandler(config_store=store)
    with pytest.raises(ValidationError, match="must not be empty"):
        tmdb_handler.handle(SaveTmdbInfoCommand(api_key="   "))
    tmdb_handler.handle(SaveTmdbInfoCommand(api_key=_SAMPLE_TMDB))
    assert store.saved_key == _SAMPLE_TMDB

    col_handler = SaveCollectionInfoHandler(config_store=store)
    with pytest.raises(ValidationError, match="At least one"):
        col_handler.handle(SaveCollectionInfoCommand())
    col_handler.handle(SaveCollectionInfoCommand(movies_directory=tmp_path))
    assert store.saved_collection == CollectionConfig(movies_directory=tmp_path)
