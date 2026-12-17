import pytest

from music_cli.downloads import MusicError, Registry, Track, options
from music_cli.providers import Provider


def test_no_permission():
    with pytest.raises(MusicError):
        options(Registry({"test": Provider()}), Track("test:1", "A"))
