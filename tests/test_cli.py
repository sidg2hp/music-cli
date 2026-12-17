from importlib.metadata import version


def test_version():
    assert version("music-cli").startswith("0.")
