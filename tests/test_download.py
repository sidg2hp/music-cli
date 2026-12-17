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


def test_encode(tmp_path):
    import shutil
    import wave

    from music_cli.convert import convert, probe

    if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
        pytest.skip("requires FFmpeg")
    src = tmp_path / "tone.wav"
    with wave.open(str(src), "wb") as w:
        w.setparams((1, 2, 44100, 0, "NONE", ""))
        w.writeframes(bytes(88200))
    assert probe(convert(src, "flac", "")).codec == "flac"


def test_warning(tmp_path, monkeypatch):
    from music_cli.downloads import Media, export

    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(MusicError, match="allow-lossy"):
        export(Track("local:1", "title"), Media("mp3", "x", 128), "flac", "", tmp_path, False)


def test_metadata(tmp_path):
    import shutil
    import wave

    import mutagen

    from music_cli.downloads import Media, save

    if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
        pytest.skip("requires FFmpeg")
    p = tmp_path / "a.wav"
    with wave.open(str(p), "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(bytes(16000))
    dest = p.with_suffix(".flac")
    save(Track("local:1", "Name", "Artist"), Media("pcm_s16le", str(p)), dest, "flac")
    assert mutagen.File(dest)["title"] == ["Name"]


def test_transfer(tmp_path, monkeypatch, respx_mock):
    import httpx

    from music_cli.downloads import Media, save

    url = "https://example.org/music"
    dest = tmp_path / "out.mp3"
    args = Track("jamendo:1", "Title"), Media("mp3", url), dest
    route = respx_mock.get(url)
    route.mock(side_effect=httpx.ReadError("cancelled"))
    with pytest.raises(httpx.ReadError):
        save(*args)
    assert not dest.exists() and not list(tmp_path.iterdir())
    route.mock(side_effect=None, return_value=httpx.Response(200, content=b"invalid"))
    monkeypatch.setattr("music_cli.audio.probe", lambda path: Media("unknown", ""))
    with pytest.raises(MusicError):
        save(*args)
    assert not dest.exists()
