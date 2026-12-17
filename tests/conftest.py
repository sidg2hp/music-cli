import pytest


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("MUSIC_HOME", str(tmp_path))
    monkeypatch.delenv("JAMENDO_CLIENT_ID", raising=False)
