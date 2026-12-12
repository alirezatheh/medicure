# Contributing to medicure

Thank you for helping improve `medicure`.

---

## Development Setup
1. Install Python `3.14` (see `.python-version`; CI verifies Python `3.11`–`3.14`).
2. Create a virtual environment and install development dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/pre-commit install --hook-type pre-commit --hook-type commit-msg
```

---

## Architecture
`medicure` follows Clean Architecture with CQRS handlers and `inject`-based dependency injection:

- `src/medicure/domain/`: Pure models, exceptions, filename/track matching, and safe `mkvmerge` argument builders.
- `src/medicure/application/`: Protocol ports plus command and query handlers.
- `src/medicure/infrastructure/`: `httpx` TMDB client, `pymediainfo` probe adapter, `subprocess` `mkvmerge` runner, and JSON configuration store.
- `src/medicure/presentation/`: Public `Medicure` facade and Typer CLI (`medicure`).

---

## Quality Gates
Run these checks before opening a pull request:

```bash
.venv/bin/pre-commit run --all-files
.venv/bin/mypy src/medicure
.venv/bin/pytest --cov --cov-report=term-missing --cov-fail-under=100 --enforce-test-budget
```
