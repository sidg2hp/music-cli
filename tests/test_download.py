import pytest

from music_cli.downloads import MusicError, Registry, Track, options
from music_cli.providers import Provider


def test_no_permission():
    with pytest.raises(MusicError):
        options(Registry({"test": Provider()}), Track("test:1", "A"))


def test_copy(tmp_path):
    from music_cli.downloads import Media, save

    src = tmp_path / "source"
    src.write_bytes(b"original")
    dest = tmp_path / "folder" / "out.wav"
    args = Track("local:1", "Title"), Media("wav", str(src)), dest
    assert save(*args) == "saved"
    assert save(*args) == "skipped"
    assert dest.read_bytes() == src.read_bytes()


def test_names(tmp_path):
    from music_cli.filenames import safe, target

    t = Track("id", "../song", "..", "NUL")
    path = target(tmp_path, t, "mp3")
    assert path.is_relative_to(tmp_path) and safe("NUL") == "_NUL"
    assert "/" not in safe(t.title)
