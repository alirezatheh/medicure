<p align="center">
  <img src="https://raw.githubusercontent.com/alirezatheh/medicure/main/docs/assets/social-preview.png" alt="medicure — Cosmetic treatment for your media library" width="100%" />
</p>

<h1 align="center">medicure</h1>

<p align="center">
  <strong>Cosmetic treatment for your media library: rename, reorder tracks, and normalize metadata for movies, TV shows, and subtitles.</strong>
</p>

<p align="center">
  <a href="https://github.com/alirezatheh/medicure/actions/workflows/ci.yml"><img src="https://github.com/alirezatheh/medicure/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://codecov.io/gh/alirezatheh/medicure"><img src="https://codecov.io/gh/alirezatheh/medicure/branch/main/graph/badge.svg" alt="codecov" /></a>
  <a href="https://pypi.org/project/medicure/"><img src="https://img.shields.io/pypi/v/medicure" alt="PyPI Version" /></a>
  <a href="https://pypi.org/project/medicure/"><img src="https://img.shields.io/pypi/pyversions/medicure" alt="Python Versions" /></a>
  <a href="https://medicure.readthedocs.io/en/stable/?badge=stable"><img src="https://readthedocs.org/projects/medicure/badge/?version=stable" alt="Documentation Status" /></a>
</p>

*Medicure* (*media* + Latin *cura*, "care") provides both a Python library and a Typer CLI to fetch canonical titles from TMDB, inspect tracks via MediaInfo, reorder and tag video/audio/subtitle streams safely via `mkvmerge` without shell interpolation, and output clean library files into `<folder> Edited/`.

---

## Requirements
- [TMDB](https://www.themoviedb.org) API Key (v3) to fetch canonical movie titles, release years, and TV season/episode names.
- [MediaInfo](https://mediaarea.net/en/MediaInfo) (`libmediainfo`) to inspect video, audio, and subtitle tracks.
- [MKVToolNix](https://mkvtoolnix.download) (`mkvmerge`) to mux treated `.mkv` and `.mks` containers.

---

## Installation
```bash
pip install medicure
```

---

## Quick Start

### Python API
```python
import os
from pathlib import Path

from medicure import DubbingSupplier, Medicure

medicure = Medicure(
    tmdb_api_key=os.environ["TMDB_API_KEY"],
    tvshows_directory=Path("path/to/tvshows_directory"),
)
result = medicure.treat_media(
    imdb_id="tt2442560",
    file_search_patterns=["PSA"],
    video_language_code="eng",
    video_source="PSA",
    video_release_format="WEB-DL",
    dubbing_suppliers=[
        DubbingSupplier(
            name="original",
            file_id=0,
            correct_language_code="eng",
            audio_language_code="eng",
            subtitle_language_code="eng",
        ),
    ],
    season_number=6,
)
print(result.outputs)
```

Before and after directory layout:

```text
TV Shows/Peaky Blinders/
├── Series 6/
│   ├── Peaky.Blinders.S06E01.1080p.10bit.WEB-DL.x265.HEVC.PSA.AM.mkv
│   └── ...
└── Series 6 Edited/
    ├── Peaky Blinders - S06E01 - Black Day.mkv
    ├── Peaky Blinders - S06E02 - Black Shirt.mkv
    └── ...
```

Normalized track metadata:

| Type     | Title                 | Language        | Default | Forced |
|:---------|:----------------------|:----------------|:-------:|:------:|
| Video    | `PSA WEB-DL`          | English (`eng`) | Yes     | No     |
| Audio    | *(empty for primary)* | English (`eng`) | Yes     | No     |
| Subtitle | *(empty for primary)* | English (`eng`) | No      | No     |

### Command-Line Interface
Save your TMDB API key and media directories once:

```bash
medicure save tmdb-info YOUR_TMDB_API_KEY
medicure save collection-info --tvshows-directory /path/to/tvshows
```

Treat media or standalone subtitles directly from your terminal:

```bash
medicure treat media \
  tt2442560 \
  '["PSA"]' \
  eng \
  PSA \
  WEB-DL \
  '[["original", 0, "eng", "eng", "eng"]]' \
  6

medicure treat subtitle \
  tt1877830 \
  '["\\.srt"]' \
  per \
  TinyMoviez \
  WEB-DL \
  --include-full-information
```

---

## Architecture
`medicure` is structured with Clean Architecture, CQRS commands/queries routed through an in-process `Mediator`, and `inject`-based dependency injection:

```text
src/medicure/
├── domain/          # Models, exceptions, file/track matching, safe mkvmerge argv builders
├── application/     # Ports (TMDB, MediaInfo, mkvmerge, config store), CQRS Mediator & handlers
├── infrastructure/  # httpx TMDB client, pymediainfo adapter, subprocess mkvmerge, JSON store
├── presentation/    # Public Medicure facade and native Typer CLI
└── di.py            # inject DI container
```

---

## Documentation & License
Full tutorials and reference docs live on [Read the Docs](https://medicure.readthedocs.io/en/stable/). Licensed under the [MIT License](https://github.com/alirezatheh/medicure/blob/main/LICENSE).
