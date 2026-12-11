from pathlib import Path
from typing import Any

import pytest

from medicure.domain.exceptions import ConfigError
from medicure.domain.models import CollectionConfig
from medicure.infrastructure.config_store_service import JsonConfigStoreService


def test_json_config_store_round_trip_and_legacy_none(tmp_path: Path) -> None:
    """Save and reload TMDB and collection configs including legacy None."""
    store = JsonConfigStoreService(base_path=tmp_path / "cfg")

    with pytest.raises(ConfigError, match="No TMDB info found"):
        store.load_tmdb_api_key()
    with pytest.raises(ConfigError, match="No collection info found"):
        store.load_collection_config()

    store.save_tmdb_api_key("example-tmdb-key")
    assert store.load_tmdb_api_key() == "example-tmdb-key"

    movies_dir = tmp_path / "Movies"
    store.save_collection_config(CollectionConfig(movies_directory=movies_dir))
    loaded = store.load_collection_config()
    assert loaded.movies_directory == movies_dir
    assert loaded.tvshows_directory is None

    tv_dir = tmp_path / "TV"
    store.save_collection_config(CollectionConfig(tvshows_directory=tv_dir))
    loaded_tv = store.load_collection_config()
    assert loaded_tv.movies_directory is None
    assert loaded_tv.tvshows_directory == tv_dir

    # Legacy collection_info.json storing "None" strings
    (tmp_path / "cfg" / "collection_info.json").write_text(
        '{"movies_directory": "None", "tvshows_directory": "None"}\n',
        encoding="utf-8",
    )
    legacy = store.load_collection_config()
    assert legacy == CollectionConfig(None, None)


def test_json_config_store_malformed_and_platform_paths(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    """Handle invalid JSON, wrong shapes, and default OS config paths."""
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir()
    store = JsonConfigStoreService(base_path=cfg_dir)

    (cfg_dir / "tmdb_info.json").write_text("{bad", encoding="utf-8")
    with pytest.raises(ConfigError, match="Failed to read TMDB config"):
        store.load_tmdb_api_key()

    (cfg_dir / "tmdb_info.json").write_text('{"api_key": 123}', encoding="utf-8")
    with pytest.raises(ConfigError, match="Malformed TMDB config"):
        store.load_tmdb_api_key()

    (cfg_dir / "collection_info.json").write_text("{bad", encoding="utf-8")
    with pytest.raises(ConfigError, match="Failed to read collection config"):
        store.load_collection_config()

    (cfg_dir / "collection_info.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ConfigError, match="Malformed collection config"):
        store.load_collection_config()

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    default_store = JsonConfigStoreService()
    monkeypatch.setattr("platform.system", lambda: "Linux")
    assert default_store.get_base_path() == tmp_path / ".medicure"

    monkeypatch.setattr("platform.system", lambda: "Windows")
    assert default_store.get_base_path() == tmp_path / "AppData" / "Local" / "Medicure"
