from importlib.metadata import version


def test_version():
    assert version("music-cli").startswith("0.")


from typer.testing import CliRunner

from music_cli.__main__ import app


def test_help():
    for arg in ("--help", "--version"):
        assert CliRunner().invoke(app, [arg]).exit_code == 0
