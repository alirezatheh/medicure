import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import inject

from medicure.application.mediator import CommandHandler, Mediator
from medicure.application.ports import (
    ConfigStorePort,
    MediaProbePort,
    MkvMergePort,
    TmdbPort,
)
from medicure.domain.exceptions import TmdbError, ValidationError
from medicure.domain.models import (
    CollectionConfig,
    DubbingSupplier,
    FileInfo,
    TreatmentResult,
)
from medicure.domain.services import (
    COMBINED_MEDIA_SUFFIX_PATTERN,
    SUBTITLE_SUFFIX_PATTERN,
    MediaDomainService,
)


def _ensure_destination_directory(source_directory: Path) -> Path:
    """Create and return the sibling ``<source> Edited`` directory."""
    destination = Path(f"{source_directory} Edited")
    destination.mkdir(parents=True, exist_ok=True)
    return destination


@dataclass(frozen=True)
class TreatMediaCommand:
    """Command to rename, reorder tracks, and tag a movie or TV season."""

    tmdb_api_key: str
    imdb_id: str
    file_search_patterns: tuple[str, ...]
    video_language_code: str
    video_source: str
    video_release_format: str
    dubbing_suppliers: tuple[DubbingSupplier, ...]
    movies_directory: Path | None = None
    tvshows_directory: Path | None = None
    season_number: int | None = None


@Mediator.register
class TreatMediaHandler(CommandHandler[TreatMediaCommand, TreatmentResult]):
    """Handle media muxing for movies and TV show seasons."""

    @inject.autoparams()
    def __init__(
        self,
        tmdb: TmdbPort,
        media_probe: MediaProbePort,
        mkvmerge: MkvMergePort,
        domain: MediaDomainService,
    ) -> None:
        self._tmdb = tmdb
        self._media_probe = media_probe
        self._mkvmerge = mkvmerge
        self._domain = domain

    def handle(self, command: TreatMediaCommand) -> TreatmentResult:
        """Execute media treatment for a movie or a TV show season."""
        lookup = self._tmdb.find_by_imdb_id(
            imdb_id=command.imdb_id,
            api_key=command.tmdb_api_key,
        )
        if lookup.movie is not None:
            return self._treat_movie(command, lookup.movie.formatted_name)
        if lookup.tv_id is not None and lookup.tv_name is not None:
            return self._treat_tv_season(command, lookup.tv_id, lookup.tv_name)
        raise TmdbError(f"No movie or TV show found for IMDb ID {command.imdb_id!r}.")

    def _treat_movie(
        self,
        command: TreatMediaCommand,
        movie_name: str,
    ) -> TreatmentResult:
        """Treat a single movie folder into ``<movie> Edited/<movie>.mkv``."""
        if command.movies_directory is None:
            raise ValidationError("Movies directory has not been given for a movie.")
        movie_directory = command.movies_directory / movie_name
        file_infos = self._domain.match_movie_files(
            movie_directory.iterdir(),
            command.file_search_patterns,
            file_suffix_pattern=COMBINED_MEDIA_SUFFIX_PATTERN,
        )
        if not file_infos:
            raise ValidationError(
                f"No matching media files found in {movie_directory}."
            )
        destination = _ensure_destination_directory(movie_directory)
        output_path = destination / f"{movie_name}.mkv"
        self._mux_files(command, file_infos, output_path)
        return TreatmentResult(outputs=(output_path,))

    def _treat_tv_season(
        self,
        command: TreatMediaCommand,
        tv_id: int,
        tv_name: str,
    ) -> TreatmentResult:
        """Treat all available episodes in a TV show season directory."""
        if command.tvshows_directory is None:
            raise ValidationError(
                "TV shows directory has not been given for a TV show."
            )
        if command.season_number is None:
            raise ValidationError("`season_number` has not been given for a TV show.")
        season = self._tmdb.get_season(
            tv_id=tv_id,
            tv_name=tv_name,
            season_number=command.season_number,
            api_key=command.tmdb_api_key,
        )
        season_directory = (
            command.tvshows_directory / season.show_name / season.season_name
        )
        season_files = self._domain.match_season_files(
            season_directory.iterdir(),
            command.file_search_patterns,
            file_suffix_pattern=COMBINED_MEDIA_SUFFIX_PATTERN,
        )
        destination = _ensure_destination_directory(season_directory)

        outputs: list[Path] = []
        for episode in season.episodes:
            if episode.episode_number not in season_files:
                continue
            output_path = destination / (
                f"{season.show_name} -"
                f" S{season.season_number:02d}E{episode.episode_number:02d} -"
                f" {episode.name}.mkv"
            )
            self._mux_files(command, season_files[episode.episode_number], output_path)
            outputs.append(output_path)
        return TreatmentResult(outputs=tuple(outputs))

    def _mux_files(
        self,
        command: TreatMediaCommand,
        file_infos: Sequence[FileInfo],
        output_path: Path,
    ) -> None:
        """Probe tracks, resolve supplier mapping, and run ``mkvmerge``."""
        probed = [
            (file_info, self._media_probe.inspect_tracks(file_info.path))
            for file_info in file_infos
        ]
        resolved = self._domain.resolve_tracks(probed, command.dubbing_suppliers)
        argv = self._domain.build_media_mkvmerge_args(
            output_path=output_path,
            file_infos=file_infos,
            resolved=resolved,
            dubbing_suppliers=command.dubbing_suppliers,
            video_language_code=command.video_language_code,
            video_source=command.video_source,
            video_release_format=command.video_release_format,
        )
        self._mkvmerge.run(argv)


@dataclass(frozen=True)
class TreatSubtitleCommand:
    """Command to rename or convert standalone subtitle files."""

    tmdb_api_key: str
    imdb_id: str
    file_search_patterns: tuple[str, ...]
    language_code: str
    source: str | None = None
    release_format: str | None = None
    include_full_information: bool = False
    movies_directory: Path | None = None
    tvshows_directory: Path | None = None
    season_number: int | None = None


@Mediator.register
class TreatSubtitleHandler(CommandHandler[TreatSubtitleCommand, TreatmentResult]):
    """Handle standalone subtitle renaming and ``.mks`` conversion."""

    @inject.autoparams()
    def __init__(
        self,
        tmdb: TmdbPort,
        mkvmerge: MkvMergePort,
        domain: MediaDomainService,
    ) -> None:
        self._tmdb = tmdb
        self._mkvmerge = mkvmerge
        self._domain = domain

    def handle(self, command: TreatSubtitleCommand) -> TreatmentResult:
        """Execute subtitle treatment for a movie or a TV show season."""
        if command.include_full_information and (
            command.source is None or command.release_format is None
        ):
            raise ValidationError(
                "When `include_full_information` is `True`, "
                "`source` and `release_format` should be given."
            )

        lookup = self._tmdb.find_by_imdb_id(
            imdb_id=command.imdb_id,
            api_key=command.tmdb_api_key,
        )
        if lookup.movie is not None:
            return self._treat_movie_subtitle(command, lookup.movie.formatted_name)
        if lookup.tv_id is not None and lookup.tv_name is not None:
            return self._treat_tv_subtitle(command, lookup.tv_id, lookup.tv_name)
        raise TmdbError(f"No movie or TV show found for IMDb ID {command.imdb_id!r}.")

    def _treat_movie_subtitle(
        self,
        command: TreatSubtitleCommand,
        movie_name: str,
    ) -> TreatmentResult:
        """Treat subtitle files for a movie directory."""
        if command.movies_directory is None:
            raise ValidationError("Movies directory has not been given for a movie.")
        movie_directory = command.movies_directory / movie_name
        file_infos = self._domain.match_movie_files(
            movie_directory.iterdir(),
            command.file_search_patterns,
            file_suffix_pattern=SUBTITLE_SUFFIX_PATTERN,
            include_full_information=command.include_full_information,
        )
        if not file_infos:
            raise ValidationError(
                f"No matching subtitle files found in {movie_directory}."
            )
        destination = _ensure_destination_directory(movie_directory)
        output_stem = destination / f"{movie_name}.{command.language_code}"
        outputs = self._emit_subtitles(command, file_infos, output_stem)
        return TreatmentResult(outputs=tuple(outputs))

    def _treat_tv_subtitle(
        self,
        command: TreatSubtitleCommand,
        tv_id: int,
        tv_name: str,
    ) -> TreatmentResult:
        """Treat subtitle files for all available episodes in a TV season."""
        if command.tvshows_directory is None:
            raise ValidationError(
                "TV shows directory has not been given for a TV show."
            )
        if command.season_number is None:
            raise ValidationError("`season_number` has not been given for a TV show.")
        season = self._tmdb.get_season(
            tv_id=tv_id,
            tv_name=tv_name,
            season_number=command.season_number,
            api_key=command.tmdb_api_key,
        )
        season_directory = (
            command.tvshows_directory / season.show_name / season.season_name
        )
        season_files = self._domain.match_season_files(
            season_directory.iterdir(),
            command.file_search_patterns,
            file_suffix_pattern=SUBTITLE_SUFFIX_PATTERN,
            include_full_information=command.include_full_information,
        )
        destination = _ensure_destination_directory(season_directory)

        outputs: list[Path] = []
        for episode in season.episodes:
            if episode.episode_number not in season_files:
                continue
            output_stem = destination / (
                f"{season.show_name} -"
                f" S{season.season_number:02d}E{episode.episode_number:02d} -"
                f" {episode.name}.{command.language_code}"
            )
            outputs.extend(
                self._emit_subtitles(
                    command, season_files[episode.episode_number], output_stem
                )
            )
        return TreatmentResult(outputs=tuple(outputs))

    def _emit_subtitles(
        self,
        command: TreatSubtitleCommand,
        file_infos: Sequence[FileInfo],
        output_stem: Path,
    ) -> list[Path]:
        """Mux into ``.mks`` or copy and rename matched subtitle files."""
        if command.include_full_information:
            output_path = Path(f"{output_stem}.mks")
            argv = self._domain.build_subtitle_mkvmerge_args(
                output_path=output_path,
                input_path=file_infos[0].path,
                language_code=command.language_code,
                source=command.source or "",
                release_format=command.release_format or "",
            )
            self._mkvmerge.run(argv)
            return [output_path]

        outputs: list[Path] = []
        for file_info in file_infos:
            final_path = Path(f"{output_stem}{file_info.path.suffix}")
            shutil.copyfile(file_info.path, final_path)
            outputs.append(final_path)
        return outputs


@dataclass(frozen=True)
class SaveTmdbInfoCommand:
    """Command to persist a TMDB API key."""

    api_key: str


@Mediator.register
class SaveTmdbInfoHandler(CommandHandler[SaveTmdbInfoCommand, Path]):
    """Persist TMDB API credentials using the configured store."""

    @inject.autoparams()
    def __init__(self, config_store: ConfigStorePort) -> None:
        self._config_store = config_store

    def handle(self, command: SaveTmdbInfoCommand) -> Path:
        """Save the TMDB API key after verifying it is non-empty."""
        if not command.api_key.strip():
            raise ValidationError("TMDB API key must not be empty.")
        return self._config_store.save_tmdb_api_key(command.api_key)


@dataclass(frozen=True)
class SaveCollectionInfoCommand:
    """Command to persist movies and TV shows library paths."""

    movies_directory: Path | None = None
    tvshows_directory: Path | None = None


@Mediator.register
class SaveCollectionInfoHandler(CommandHandler[SaveCollectionInfoCommand, Path]):
    """Persist library directories using the configured store."""

    @inject.autoparams()
    def __init__(self, config_store: ConfigStorePort) -> None:
        self._config_store = config_store

    def handle(self, command: SaveCollectionInfoCommand) -> Path:
        """Save collection directories, requiring at least one path."""
        if command.movies_directory is None and command.tvshows_directory is None:
            raise ValidationError(
                "At least one of `--movies-directory` and "
                "`--tvshows-directory` should be given."
            )
        return self._config_store.save_collection_config(
            CollectionConfig(
                movies_directory=command.movies_directory,
                tvshows_directory=command.tvshows_directory,
            )
        )
