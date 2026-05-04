.PHONY: install hooks-install hooks-run lock

install:
	uv sync --locked

hooks-install:
	uv run pre-commit install --install-hooks

hooks-run:
	uv run pre-commit run --all-files

lock:
	uv lock
