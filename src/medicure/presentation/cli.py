from pathlib import Path
from typing import Annotated

import inject
import typer

from medicure.application.commands import (
    SaveCollectionInfoCommand,
    SaveCollectionInfoHandler,
    SaveTmdbInfoCommand,
    SaveTmdbInfoHandler,
)
from medicure.application.queries import (
    LoadCollectionInfoHandler,
    LoadCollectionInfoQuery,
    LoadTmdbInfoHandler,
    LoadTmdbInfoQuery,
)
from medicure.di import DIContainer
from medicure.domain.exceptions import MedicureError
from medicure.domain.models import DubbingSupplier
from medicure.presentation.cli_types import parse_data_list, parse_string_list
from medicure.presentation.facade import Medicure
from medicure.version import __version__

app = typer.Typer(
    name="medicure",
    help="Cosmetic treatment for your media library.",
    no_args_is_help=True,
    context_settings={"help_option_names": ["-h", "--help"]},
)
save_app = typer.Typer(
    help="Persist TMDB credentials and media library paths locally.",
    no_args_is_help=True,
)
treat_app = typer.Typer(
    help="Treat movies, TV show seasons, and standalone subtitle files.",
    no_args_is_help=True,
)
app.add_typer(save_app, name="save")
app.add_typer(treat_app, name="treat")


@app.callback(invoke_without_command=True)
def version_callback(
    version: Annotated[
        bool,
        typer.Option(
            "-v",
            "--version",
            is_eager=True,
            help="Show medicure version and exit.",
        ),
    ] = False,
) -> None:
    """Display the installed medicure version when requested."""
    if version:
        typer.echo(__version__)
        raise typer.Exit()


@save_app.command("tmdb-info")
def save_tmdb_info(
    api_key: Annotated[str, typer.Argument(help="Your TMDB v3 API key.")],
) -> None:
    """Save the TMDB API key in the local configuration directory."""
    DIContainer.configure()
    try:
        inject.instance(SaveTmdbInfoHandler).handle(
            SaveTmdbInfoCommand(api_key=api_key)
        )
    except MedicureError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo("Your TMDB info has been saved successfully.")


@save_app.command("collection-info")
def save_collection_info(
    movies_directory: Annotated[
        Path | None,
        typer.Option(
            "-md",
            "--movies-directory",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Directory containing your movies library.",
        ),
    ] = None,
    tvshows_directory: Annotated[
        Path | None,
        typer.Option(
            "-td",
            "--tvshows-directory",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Directory containing your TV shows library.",
        ),
    ] = None,
) -> None:
    """Save movies and TV shows library paths in local configuration."""
    DIContainer.configure()
    try:
        inject.instance(SaveCollectionInfoHandler).handle(
            SaveCollectionInfoCommand(
                movies_directory=movies_directory,
                tvshows_directory=tvshows_directory,
            )
        )
    except MedicureError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo("Your collection info has been saved successfully.")


@treat_app.command("media")
def treat_media(
    imdb_id: Annotated[str, typer.Argument(help="IMDb identifier.")],
    file_search_patterns: Annotated[
        str,
        typer.Argument(
            help="JSON list of regex patterns locating input files.",
        ),
    ],
    video_language_code: Annotated[
        str,
        typer.Argument(help="3-letter ISO 639-2 language code for video."),
    ],
    video_source: Annotated[
        str,
        typer.Argument(help="Video encoder or release source name."),
    ],
    video_release_format: Annotated[
        str,
        typer.Argument(help="Video release format (e.g. WEB-DL, Blu-ray)."),
    ],
    dubbing_suppliers: Annotated[
        str,
        typer.Argument(
            help="JSON list of DubbingSupplier positional lists or dicts.",
        ),
    ],
    season_number: Annotated[
        int | None,
        typer.Argument(help="Season number when treating a TV show."),
    ] = None,
) -> None:
    """Rename, reorder tracks, and normalize metadata for media files."""
    patterns = parse_string_list(file_search_patterns)
    suppliers = parse_data_list(dubbing_suppliers, DubbingSupplier)
    DIContainer.configure()
    try:
        api_key = inject.instance(LoadTmdbInfoHandler).handle(LoadTmdbInfoQuery())
        collection = inject.instance(LoadCollectionInfoHandler).handle(
            LoadCollectionInfoQuery()
        )
        facade = Medicure(
            tmdb_api_key=api_key,
            movies_directory=collection.movies_directory,
            tvshows_directory=collection.tvshows_directory,
        )
        result = facade.treat_media(
            imdb_id=imdb_id,
            file_search_patterns=patterns,
            video_language_code=video_language_code,
            video_source=video_source,
            video_release_format=video_release_format,
            dubbing_suppliers=suppliers,
            season_number=season_number,
        )
    except MedicureError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    for output in result.outputs:
        typer.echo(f"Created: {output}")


@treat_app.command("subtitle")
def treat_subtitle(
    imdb_id: Annotated[str, typer.Argument(help="IMDb identifier.")],
    file_search_patterns: Annotated[
        str,
        typer.Argument(
            help="JSON list of regex patterns locating subtitle files.",
        ),
    ],
    language_code: Annotated[
        str,
        typer.Argument(help="3-letter ISO 639-2 language code for subtitle."),
    ],
    source: Annotated[
        str | None,
        typer.Argument(help="Subtitle source name (for .mks output)."),
    ] = None,
    release_format: Annotated[
        str | None,
        typer.Argument(help="Synced video release format (for .mks output)."),
    ] = None,
    season_number: Annotated[
        int | None,
        typer.Argument(help="Season number when treating a TV show."),
    ] = None,
    include_full_information: Annotated[
        bool,
        typer.Option(
            "-i",
            "--include-full-information",
            help="Wrap subtitle into tagged .mks via mkvmerge.",
        ),
    ] = False,
) -> None:
    """Rename standalone subtitle files or wrap them into ``.mks`` files."""
    patterns = parse_string_list(file_search_patterns)
    DIContainer.configure()
    try:
        api_key = inject.instance(LoadTmdbInfoHandler).handle(LoadTmdbInfoQuery())
        collection = inject.instance(LoadCollectionInfoHandler).handle(
            LoadCollectionInfoQuery()
        )
        facade = Medicure(
            tmdb_api_key=api_key,
            movies_directory=collection.movies_directory,
            tvshows_directory=collection.tvshows_directory,
        )
        result = facade.treat_subtitle(
            imdb_id=imdb_id,
            file_search_patterns=patterns,
            language_code=language_code,
            source=source,
            release_format=release_format,
            include_full_information=include_full_information,
            season_number=season_number,
        )
    except MedicureError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    for output in result.outputs:
        typer.echo(f"Created: {output}")


def main() -> None:
    """Run the medicure CLI application."""
    app()
