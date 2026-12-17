check:
	uv run ruff format --check src tests
	uv run ruff check src tests
	uv run mypy src
	uv run pytest

install-local:
	uv tool install .
