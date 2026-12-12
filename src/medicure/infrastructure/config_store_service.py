import json
import platform
from pathlib import Path

from medicure.domain.exceptions import ConfigError
from medicure.domain.models import CollectionConfig


class JsonConfigStoreService:
    """Persist TMDB and library directory configuration as local JSON."""

    def __init__(self, *, base_path: Path | None = None) -> None:
        self._base_path = base_path

    def get_base_path(self) -> Path:
        """Resolve and create the platform-specific config directory."""
        if self._base_path is not None:
            resolved = self._base_path
        elif platform.system() == "Windows":
            resolved = Path("~/AppData/Local/Medicure").expanduser()
        else:
            resolved = Path("~/.medicure").expanduser()
        resolved.mkdir(parents=True, exist_ok=True)
        return resolved

    def save_tmdb_api_key(self, api_key: str) -> Path:
        """Persist the TMDB API key in ``tmdb_info.json``."""
        info_path = self.get_base_path() / "tmdb_info.json"
        payload = {"api_key": api_key}
        info_path.write_text(
            json.dumps(payload, indent=4, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return info_path

    def load_tmdb_api_key(self) -> str:
        """Load the persisted TMDB API key from ``tmdb_info.json``."""
        info_path = self.get_base_path() / "tmdb_info.json"
        if not info_path.exists():
            raise ConfigError(
                "No TMDB info found. Save it first with `medicure save tmdb-info`."
            )
        try:
            payload = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(
                f"Failed to read TMDB config at {info_path}: {exc}"
            ) from exc
        api_key = payload.get("api_key") if isinstance(payload, dict) else None
        if not isinstance(api_key, str):
            raise ConfigError(f"Malformed TMDB config at {info_path}.")
        return api_key

    def save_collection_config(self, config: CollectionConfig) -> Path:
        """Persist library directories in ``collection_info.json``."""
        info_path = self.get_base_path() / "collection_info.json"
        payload = {
            "movies_directory": (
                str(config.movies_directory)
                if config.movies_directory is not None
                else None
            ),
            "tvshows_directory": (
                str(config.tvshows_directory)
                if config.tvshows_directory is not None
                else None
            ),
        }
        info_path.write_text(
            json.dumps(payload, indent=4, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return info_path

    def load_collection_config(self) -> CollectionConfig:
        """Load library directories from ``collection_info.json``."""
        info_path = self.get_base_path() / "collection_info.json"
        if not info_path.exists():
            raise ConfigError(
                "No collection info found. Save it first with "
                "`medicure save collection-info`."
            )
        try:
            payload = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(
                f"Failed to read collection config at {info_path}: {exc}"
            ) from exc
        if not isinstance(payload, dict):
            raise ConfigError(f"Malformed collection config at {info_path}.")

        movies_raw = payload.get("movies_directory")
        tvshows_raw = payload.get("tvshows_directory")
        return CollectionConfig(
            movies_directory=(
                Path(movies_raw)
                if isinstance(movies_raw, str) and movies_raw != "None"
                else None
            ),
            tvshows_directory=(
                Path(tvshows_raw)
                if isinstance(tvshows_raw, str) and tvshows_raw != "None"
                else None
            ),
        )
