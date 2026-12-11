from collections.abc import Sequence
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from medicure.application.ports import (
    ConfigStorePort,
    MediaProbePort,
    MkvMergePort,
    TmdbPort,
)
from medicure.di import DIContainer
from medicure.domain.models import (
    MediaLookupResult,
    MovieInfo,
    SeasonInfo,
    TrackMetadata,
)
from medicure.infrastructure.config_store_service import JsonConfigStoreService
from medicure.presentation.cli import app, main
from medicure.version import __version__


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
    def run(self, argv: Sequence[str]) -> None:
        return None


def _bind_cli_fakes(cfg_dir: Path) -> None:
    DIContainer.configure(
        lambda binder: (
            binder.bind(ConfigStorePort, JsonConfigStoreService(base_path=cfg_dir)),
            binder.bind(TmdbPort, _StubTmdb()),
            binder.bind(MediaProbePort, _StubProbe()),
            binder.bind(MkvMergePort, _StubMkvMerge()),
        ),
        clear=True,
    )


def test_cli_version_and_save_commands(tmp_path: Path) -> None:
    """Verify --version and save subcommands handle success and errors."""
    runner = CliRunner()
    _bind_cli_fakes(tmp_path / "cfg")

    ver_res = runner.invoke(app, ["--version"])
    assert ver_res.exit_code == 0
    assert __version__ in ver_res.stdout

    bad_key = runner.invoke(app, ["save", "tmdb-info", "   "])
    assert bad_key.exit_code == 1

    ok_key = runner.invoke(app, ["save", "tmdb-info", "example-key"])
    assert ok_key.exit_code == 0
    assert "saved successfully" in ok_key.stdout

    no_dirs = runner.invoke(app, ["save", "collection-info"])
    assert no_dirs.exit_code == 1

    movies_dir = tmp_path / "Movies"
    movies_dir.mkdir()
    ok_dirs = runner.invoke(
        app,
        ["save", "collection-info", "--movies-directory", str(movies_dir)],
    )
    assert ok_dirs.exit_code == 0


def test_cli_treat_media_and_subtitle_success_and_errors(
    tmp_path: Path,
) -> None:
    """Verify treat media and subtitle commands return proper exit codes."""
    runner = CliRunner()
    cfg_dir = tmp_path / "cfg"
    _bind_cli_fakes(cfg_dir)

    # Missing config should exit with code 1
    no_cfg_media = runner.invoke(
        app,
        ["treat", "media", "tt1877830", '["PSA"]', "eng", "PSA", "WEB-DL", "[]"],
    )
    assert no_cfg_media.exit_code == 1

    no_cfg_sub = runner.invoke(
        app, ["treat", "subtitle", "tt1877830", '[".srt"]', "per"]
    )
    assert no_cfg_sub.exit_code == 1

    movies_dir = tmp_path / "Movies"
    movie_dir = movies_dir / "The Batman - 2022"
    movie_dir.mkdir(parents=True)
    (movie_dir / "The.Batman.PSA.mkv").write_bytes(b"mkv")
    (movie_dir / "The.Batman.srt").write_text("sub\n")

    runner.invoke(app, ["save", "tmdb-info", "example-key"])
    runner.invoke(
        app,
        ["save", "collection-info", "--movies-directory", str(movies_dir)],
    )

    ok_media = runner.invoke(
        app,
        [
            "treat",
            "media",
            "tt1877830",
            '["PSA"]',
            "eng",
            "PSA",
            "WEB-DL",
            '[["original", 0, "eng", "eng"]]',
        ],
    )
    assert ok_media.exit_code == 0
    assert "Created:" in ok_media.stdout

    ok_sub = runner.invoke(
        app,
        ["treat", "subtitle", "tt1877830", r'["\\.srt"]', "per"],
    )
    assert ok_sub.exit_code == 0
    assert "Created:" in ok_sub.stdout


def test_cli_main_invokes_app(monkeypatch: Any) -> None:
    """Verify the console script entrypoint delegates to the Typer app."""
    called: list[bool] = []
    monkeypatch.setattr("medicure.presentation.cli.app", lambda: called.append(True))
    main()
    assert called == [True]
