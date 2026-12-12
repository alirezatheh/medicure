from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from medicure.domain.exceptions import MediaToolError
from medicure.infrastructure.media_probe_service import PyMediaInfoProbeService


def test_pymediainfo_probe_converts_tracks_and_wraps_errors(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    """Convert pymediainfo Track objects and wrap runtime parse errors."""
    fake_tracks = [
        SimpleNamespace(
            track_type="Video",
            track_id=1,
            title=None,
            language=None,
            other_language=None,
        ),
        SimpleNamespace(
            track_type="Audio",
            track_id="2",
            title="Studio",
            language="en",
            other_language=["en", "eng"],
        ),
        SimpleNamespace(
            track_type="Text",
            track_id=None,
            title=None,
            language=None,
            other_language=[],
        ),
    ]
    monkeypatch.setattr(
        "medicure.infrastructure.media_probe_service.MediaInfo.parse",
        lambda path: SimpleNamespace(tracks=fake_tracks),
    )

    service = PyMediaInfoProbeService()
    result = service.inspect_tracks(tmp_path / "sample.mkv")
    assert len(result) == 3
    assert result[0].track_type == "Video"
    assert result[0].track_id == 1
    assert result[1].track_id == 2
    assert result[1].other_languages == ("en", "eng")
    assert result[2].track_id is None

    def _fail(path: Path) -> Any:
        raise OSError("libmediainfo missing")

    monkeypatch.setattr(
        "medicure.infrastructure.media_probe_service.MediaInfo.parse", _fail
    )
    with pytest.raises(MediaToolError, match="MediaInfo failed"):
        service.inspect_tracks(tmp_path / "sample.mkv")
