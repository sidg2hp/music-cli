from importlib.metadata import version

from typer.testing import CliRunner

from music_cli.__main__ import app


def test_help():
    for arg in ("--help", "--version"):
        assert CliRunner().invoke(app, [arg]).exit_code == 0


def test_doctor(monkeypatch):
    monkeypatch.setenv("JAMENDO_CLIENT_ID", "secret123")
    result = CliRunner().invoke(app, ["doctor", "--json"])
    assert result.exit_code == 0 and "secret123" not in result.stdout


def test_version():
    assert version("music-cli").startswith("0.")


def test_search_empty():
    r = CliRunner().invoke(app, ["search", "missing", "--source", "local", "--json"])
    assert r.exit_code == 0 and r.stdout.strip() == "[]"
