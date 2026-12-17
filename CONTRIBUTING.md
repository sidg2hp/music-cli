# Development

Use Python 3.12+ and uv. Run `uv sync --locked`, then `make check` or the
equivalent commands in the Makefile. Install hooks with `uv run pre-commit install`.
Use one small change per commit with relevant tests. Keep tests independent
of external music services. Use synthetic media. Open draft PRs against the
previous phase, list checks and limitations, and preserve the commits on merge.

Licensing is pending. Please discuss proposals in an issue before submitting code.
