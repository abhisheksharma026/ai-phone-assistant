# AI Phone Assistant

Minimal repository scaffold for the phone assistant backend.

## End goal

The goal of this repository is to grow into a production-style backend for a voice assistant that can handle routine appointment flows such as booking, rescheduling, cancellation, and human handoff.

## What is in the repo right now

- `pyproject.toml` for project metadata and dependency management with `uv`
- `uv.lock` for pinned dependency resolution
- `.pre-commit-config.yaml` for basic local checks
- `Makefile` for the current setup commands
- `src/phone_assistant/` as the package root

## Setup

Run these from the repository root:

```bash
make install
make hooks-install
make hooks-run
```

## Notes

This is still the repo setup stage. Application code, tests, CI, and Docker will be added in later steps.
