# Changelog
All notable changes to this project will be documented in this file.

The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [Unreleased]

## [0.4.1] - 2026-12-12

### Changed
- Updated `README.md` badges to use the dynamic PyPI Python versions badge, add the Codecov badge, remove the MIT license badge, and use absolute GitHub URLs for PyPI rendering.
- Added push-to-`main` Codecov coverage upload to `.github/workflows/ci.yml`.

### Fixed
- Fixed Sphinx Read the Docs builds by adding the repository root to `sys.path` in `docs/conf.py` so `docs.typer_ext` resolves cleanly.

## [0.4.0] - 2026-12-12

### Added
- Rebuilt `medicure` under `src/medicure/` using Clean Architecture, CQRS commands/queries routed through an in-process `Mediator`, and `inject`-based dependency injection.
- Added typed domain exceptions (`MedicureError`, `ValidationError`, `TmdbError`, `MediaToolError`, `ConfigError`), immutable track resolution, and `TreatmentResult` return values.
- Added social preview banner (`docs/assets/social-preview.png`), `pyproject.toml` (`hatchling`), `.python-version` (`3.14`), `CONTRIBUTING.md`, `SECURITY.md`, strict `mypy`, `bandit`, `detect-secrets`, pre-commit hooks, and cross-OS GitHub Actions CI across Python 3.11–3.14 with 100% line and branch coverage.

### Changed
- Replaced `os.system` string interpolation for `mkvmerge` with safe list-based `subprocess.run(..., shell=False)` argument vectors.
- Replaced `tmdbsimple` global API key state with an injectable `httpx` TMDB v3 client.
- Upgraded to native modern Typer `click_type` parameter parsing, removing the `typer_patch` site-packages mutation hack and `rich-click==1.5.2`.
- Upgraded `.github/workflows/publish.yaml` to `alirezatheh/auto-bump-versions@v2`, `alirezatheh/pypi-auto-publish@v2`, and `alirezatheh/github-auto-publish@v2` with `[tool.bumpver]` in `pyproject.toml` and an upstream verification job.

### Fixed
- Fixed CLI error exit codes that `rich-click` previously masked as exit code `0`.
- Fixed `save collection-info` persisting `"None"` strings instead of JSON `null` when only one library directory is configured.
- Stopped mutating caller-supplied `DubbingSupplier` instances during media treatment.


## [0.3.0] - 2023-03-07
### Added
- Added Medicure's documentation
- Added support for Python `3.11`
- Added [Rich](https://github.com/Textualize/rich) integration to beatify CLI
  outputs

### Changed
- Updated publish Python version to `3.11`

### Fixed
- Removed type hints from docstrings
- Adjusted CLI tests with Rich integration
- Fixed Typer's patch issue with PyPI


## [0.2.0] - 2022-06-15
### Added
- Added pre-commit ci support
- Added [Codecov](https://about.codecov.io) support
- Added CLI tests
- Added TMDB mocks to minimize tests' runtime
- Added `to_list` and `to_dict` converters to `DubbingSupplier` so can be
  easily used in Medicure's CLI
- Added tests workflow
- Added treat tests
- Enabled direct subtitle injecting when treating media
- Added pre-commit ci for auto updating pre-commit hooks
- Medicure now keeps actions up to date with Dependabot

### Changed
- Updated Medicure's CLI base path for all platforms
- Improved tests' parameterizing
- Changed Typer patch method to use pure patch files
- Improved treat tests code coverage
- Improved extracting episode number from file names
- Improved saving file tracks' info
- Improved pip caching in publish workflow
- Treated subtitle files when `include_full_information` is `False`, now will
  be copied to destination directory before renaming.
- Treated movies and subtitles are now being created in a different directory
  from the original files.

### Fixed
- Fixed Typer patch bug in Windows
- Fixed a bug in treating `.sub` files
- Fixed CLI's error messages
- Fixed publish workflow's pip caching
- Fixed a bug in extracting release year for movies
- Fixed a bug in extracting track info from subtitle files
- Fixed `mkvmerge`'s `--no-subtitles` flag when dubbing supplier has no
  subtitle tracks
- Fixed a bug in extracting `track_id` from subtitle files


## [0.1.5] - 2022-05-28
### Added
- Added [BumpVer](https://github.com/mbarkhau/bumpver) config
- Added extras requirements
- Added `CODE_OF_CONDUCT.md`
- Added `CHANGELOG.md`
- Added PyPI labels to `README.md`

### Changed
- Reformatted `CHANGELOG.md` to
  [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) format
- Improved media and subtitle patterns
- Improved Typer patch speed

### Fixed
- Added `MANIFEST.in` to include extras requirements in source builds
- Removed unnecessary exclusion from `pre-commit` excludes
- Set minimum Python version to `3.8`


## [0.0.4] - 2022-05-13
### Added
- Added Medicure to PyPI

### Fixed
- Removed direct dependencies


## [0.0.3] - 2022-05-14
### Added
- Added First version of Python package added
- First version of CLI added


[Unreleased]: https://github.com/alirezatheh/medicure/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/alirezatheh/medicure/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/alirezatheh/medicure/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/alirezatheh/medicure/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/alirezatheh/medicure/compare/v0.1.5...v0.2.0
[0.1.5]: https://github.com/alirezatheh/medicure/compare/v0.0.4...v0.1.5
[0.0.4]: https://github.com/alirezatheh/medicure/compare/v0.0.3...v0.0.4
[0.0.3]: https://github.com/alirezatheh/medicure/releases/tag/v0.0.3
