import pytest

from music_cli.lyrics import MusicError, lyrics, sidecar


def test_sidecars(tmp_path, capsys):
    path = tmp_path / "song.wav"
    path.touch()
    with pytest.raises(MusicError):
        sidecar(path)
    path.with_suffix(".txt").write_text("Morning", "utf-8-sig")
    lyrics(path)
    assert capsys.readouterr().out.strip() == "Morning"
    path.with_suffix(".lrc").write_text("[00:01.00]Morning", "utf8")
    assert sidecar(path).startswith("[00:01")
