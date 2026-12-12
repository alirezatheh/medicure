import http.server
import json
import shutil
import socketserver
import threading
from collections.abc import Generator, Sequence
from pathlib import Path

import pytest
from pymediainfo import MediaInfo
from typer.testing import CliRunner

from medicure import DubbingSupplier, Medicure
from medicure.application.ports import (
    ConfigStorePort,
    MediaProbePort,
    MkvMergePort,
    TmdbPort,
)
from medicure.di import DIContainer
from medicure.domain.models import TrackMetadata
from medicure.infrastructure.config_store_service import JsonConfigStoreService
from medicure.infrastructure.media_probe_service import PyMediaInfoProbeService
from medicure.infrastructure.mkvmerge_service import SubprocessMkvMergeService
from medicure.infrastructure.tmdb_service import HttpxTmdbService
from medicure.presentation.cli import app

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class _TmdbStubHandler(http.server.BaseHTTPRequestHandler):
    """Serve realistic TMDB v3 JSON responses for local integration tests."""

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        routes = {
            "/3/find/tt1877830": {
                "movie_results": [
                    {"title": "The Batman", "release_date": "2022-03-01"}
                ],
                "tv_results": [],
            },
            "/3/find/tt2442560": {
                "movie_results": [],
                "tv_results": [{"id": 60574, "name": "Peaky Blinders"}],
            },
            "/3/tv/60574/season/6": {
                "name": "Series 6",
                "episodes": [
                    {"episode_number": 1, "name": "Black Day"},
                    {"episode_number": 2, "name": "Black Shirt"},
                    {"episode_number": 3, "name": "Gold"},
                    {"episode_number": 4, "name": "Sapphire"},
                    {"episode_number": 5, "name": "The Road to Hell"},
                    {"episode_number": 6, "name": "Lock and Key"},
                ],
            },
        }
        payload = routes.get(path)
        if payload is None:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return None


class _FastHTTPServer(http.server.ThreadingHTTPServer):
    """Local HTTP server that avoids slow reverse DNS lookups on bind."""

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = int(port)


@pytest.fixture()
def tmdb_server_url() -> Generator[str, None, None]:
    """Start a local HTTP server mimicking TMDB v3 endpoints."""
    server = _FastHTTPServer(("127.0.0.1", 0), _TmdbStubHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/3"
    finally:
        server.shutdown()
        server.server_close()


def test_cli_end_to_end_with_local_tmdb_server_and_fixture_data(
    tmp_path: Path,
    tmdb_server_url: str,
) -> None:
    """Exercise full CLI flow against real fixture layout and HTTP TMDB."""
    library_copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, library_copy)
    cfg_dir = tmp_path / "cfg"
    recorded_cmds: list[list[str]] = []

    class _FixtureProbe:
        def inspect_tracks(self, file_path: Path) -> tuple[TrackMetadata, ...]:
            if file_path.suffix == ".mkv":
                return (
                    TrackMetadata("Video", 1, None, None),
                    TrackMetadata("Audio", 2, None, "en", ("en", "eng")),
                    TrackMetadata("Text", 3, None, "en", ("en", "eng")),
                )
            if file_path.suffix == ".mka":
                return (TrackMetadata("Audio", 1, "TinyMoviez.co", None, ()),)
            return (TrackMetadata("Text", None, None, None, ()),)

    class _FixtureMkvMerge:
        def run(self, argv: Sequence[str]) -> None:
            recorded_cmds.append(list(argv))
            out_idx = list(argv).index("-o") + 1
            Path(argv[out_idx]).write_bytes(b"treated-container")

    DIContainer.configure(
        lambda binder: (
            binder.bind(ConfigStorePort, JsonConfigStoreService(base_path=cfg_dir)),
            binder.bind(TmdbPort, HttpxTmdbService(base_url=tmdb_server_url)),
            binder.bind(MediaProbePort, _FixtureProbe()),
            binder.bind(MkvMergePort, _FixtureMkvMerge()),
        ),
        clear=True,
    )

    runner = CliRunner()
    assert runner.invoke(app, ["save", "tmdb-info", "example-key"]).exit_code == 0
    assert (
        runner.invoke(
            app,
            [
                "save",
                "collection-info",
                "--movies-directory",
                str(library_copy / "Movies"),
                "--tvshows-directory",
                str(library_copy / "TV Shows"),
            ],
        ).exit_code
        == 0
    )

    tv_res = runner.invoke(
        app,
        [
            "treat",
            "media",
            "tt2442560",
            json.dumps([r"\.mkv", r"\.mka", r"\.srt"]),
            "eng",
            "PSA",
            "WEB-DL",
            json.dumps(
                [
                    ["original", 0, "eng", "eng", "eng"],
                    ["TinyMoviez", 1, "per", None, None, r"TinyMoviez\.co"],
                    ["TinyMoviez", 2, "per"],
                ]
            ),
            "6",
        ],
    )
    assert tv_res.exit_code == 0
    assert len(recorded_cmds) == 6
    edited_dir = library_copy / "TV Shows" / "Peaky Blinders" / "Series 6 Edited"
    assert (edited_dir / "Peaky Blinders - S06E01 - Black Day.mkv").exists()
    assert (edited_dir / "Peaky Blinders - S06E06 - Lock and Key.mkv").exists()

    sub_res = runner.invoke(
        app,
        ["treat", "subtitle", "tt1877830", json.dumps([r"\.srt"]), "per"],
    )
    assert sub_res.exit_code == 0
    assert (
        library_copy
        / "Movies"
        / "The Batman - 2022 Edited"
        / "The Batman - 2022.per.srt"
    ).exists()


@pytest.mark.skipif(
    shutil.which("mkvmerge") is None or not MediaInfo.can_parse(),
    reason="Requires native mkvmerge and libmediainfo binaries.",
)
def test_real_mkvmerge_and_mediainfo_movie_muxing(
    tmp_path: Path,
    tmdb_server_url: str,
) -> None:
    """Mux fixture media with real mkvmerge and verify via MediaInfo."""
    library_copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, library_copy)

    DIContainer.configure(
        lambda binder: (
            binder.bind(TmdbPort, HttpxTmdbService(base_url=tmdb_server_url)),
            binder.bind(MediaProbePort, PyMediaInfoProbeService()),
            binder.bind(MkvMergePort, SubprocessMkvMergeService()),
        ),
        clear=True,
    )

    sample_tmdb = "sample-tmdb-value"
    medicure = Medicure(
        tmdb_api_key=sample_tmdb,
        movies_directory=library_copy / "Movies",
    )
    result = medicure.treat_media(
        imdb_id="tt1877830",
        file_search_patterns=[r"\.mkv", r"\.mka", r"\.srt"],
        video_language_code="eng",
        video_source="PSA",
        video_release_format="WEB-DL",
        dubbing_suppliers=[
            DubbingSupplier("original", 0, "eng", "eng", "eng"),
            DubbingSupplier("TinyMoviez", 1, "per", None, None, r"TinyMoviez\.co"),
            DubbingSupplier("TinyMoviez", 2, "per"),
        ],
    )
    assert len(result.outputs) == 1
    output_file = result.outputs[0]
    assert output_file.exists()

    info = MediaInfo.parse(output_file)
    non_general = [t for t in info.tracks if t.track_type != "General"]
    assert [t.track_type for t in non_general] == [
        "Video",
        "Audio",
        "Audio",
        "Text",
        "Text",
    ]
    assert non_general[0].title == "PSA WEB-DL"
    assert non_general[1].language == "en"
    assert non_general[1].default == "Yes"
    assert non_general[2].title == "TinyMoviez"
    assert non_general[2].language == "fa"
    assert non_general[2].default == "No"
    assert non_general[4].title == "TinyMoviez"
    assert non_general[4].language == "fa"
