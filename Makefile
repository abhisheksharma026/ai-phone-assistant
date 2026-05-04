.PHONY: install hooks-install hooks-run lock

install:
	uv sync

hooks-install:
	uv run pre-commit install

hooks-run:
	uv run pre-commit run --all-files

lock:
	uv lock
