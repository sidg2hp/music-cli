import wave

from music_cli.local import Local


async def test_local(tmp_path):
    p = tmp_path / "नमस्ते world.wav"
    with wave.open(str(p), "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(16000))
    provider = Local([str(tmp_path)])
    (track,) = await provider.search("नमस्ते", 10, "track")
    assert track.duration == 1
    assert await provider.get(track.id) == track
    assert not await provider.search("other", 10, "track")


def test_play_command(monkeypatch, tmp_path):
    from typer.testing import CliRunner

    from music_cli.__main__ import app

    p = tmp_path / "test.wav"
    with wave.open(str(p), "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(16000))
    observed = []
    monkeypatch.setattr(
        "music_cli.playback.listen", lambda track, media: observed.append(track.title) or "next"
    )
    r = CliRunner().invoke(app, ["play", str(p)])
    assert r.exit_code == 0 and observed == ["test"]
