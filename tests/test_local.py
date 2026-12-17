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
