import pytest

from music_cli.errors import MusicError
from music_cli.worker import launch


def test_worker_rejects_empty_queue():
    with pytest.raises(MusicError, match="Empty queue"):
        launch([], "best", "off", False)


def test_missing_player():
    from music_cli.remote import request

    with pytest.raises(MusicError, match="background player"):
        request("now")
