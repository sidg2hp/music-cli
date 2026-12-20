import json
import subprocess
import sys

import pytest

from music_cli import playback, streams
from music_cli.errors import MusicError
from music_cli.models import Media, Track
from music_cli.providers import Provider, Registry

TRACK = Track("ytmusic:track:12345678901", "Test")
AUDIO = Media(
    "opus",
    "https://example.org/secret",
    format_id="251",
    user_agent="agent",
    kbps=96,
    ext="webm",
)


def test_pipe_only_passes_one_format_over_stdin(monkeypatch):
    def command(uid):
        return [
            sys.executable,
            "-c",
            "import sys,json; print(json.dumps([sys.argv, json.load(sys.stdin)]))",
            "--dump-single-json",
            "watch",
        ]

    monkeypatch.setattr(streams, "command", command)
    with streams.audio_pipe(TRACK, AUDIO, reuse=True) as stream:
        args, data = json.load(stream)
    assert "secret" not in repr(args) and "watch" not in args
    assert args[-2:] == ["--load-info-json", "-"]
    assert args[args.index("-f") + 1] == "251"
    assert data["id"] == "12345678901" and "webpage_url" not in data
    (row,) = data["formats"]
    assert row["url"] == AUDIO.url and row["http_headers"]["User-Agent"] == "agent"
    assert row["ext"] == "webm" and row["format_id"] == "251"


@pytest.mark.parametrize(
    "result,expected",
    [("error", [True, False]), ("quit", [True]), ("next", [True]), ("finished", [True])],
)
def test_forced_pipe_refreshes_only_failed_start(monkeypatch, result, expected):
    class Source(Provider):
        name = "ytmusic"
        capabilities = frozenset({"play"})

        async def formats(self, t, download=False):
            return [Media("aac", "other", kbps=200), AUDIO]

    from music_cli.config import Settings

    cfg = Settings()
    cfg.playback.transport = "pipe"
    monkeypatch.setattr(playback, "settings", lambda: cfg)
    attempts = []

    def play(t, media, *, pipe=False, reuse=False):
        assert pipe and media is AUDIO
        attempts.append(reuse)
        return result if reuse else "finished"

    monkeypatch.setattr(playback, "listen", play)
    playback.play_one(Registry(ytmusic=Source()), TRACK, "low")
    assert attempts == expected


def test_pipe_rejects_missing_format():
    with (
        pytest.raises(MusicError, match="format ID"),
        streams.audio_pipe(TRACK, Media("opus", "file"), reuse=True),
    ):
        pytest.fail()


def test_stalled_producer_is_reaped_on_exit(monkeypatch):
    processes = []
    real = subprocess.Popen

    def capture(*args, **kwargs):
        proc = real(*args, **kwargs)
        processes.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", capture)
    monkeypatch.setattr(
        streams,
        "command",
        lambda uid: [
            sys.executable,
            "-c",
            "import time; time.sleep(60)",
            "--dump-single-json",
            "watch",
        ],
    )
    with streams.audio_pipe(TRACK, AUDIO, reuse=True):
        assert processes[0].poll() is None
    assert processes[0].poll() is not None


def test_slow_resolution_is_bounded(monkeypatch):
    def timeout(*args, **kwargs):
        assert kwargs["timeout"] <= 45
        raise subprocess.TimeoutExpired("yt-dlp", kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(MusicError, match="unavailable"):
        streams.resolve("12345678901")


def test_no_replay_after_progress_is_reset(monkeypatch):
    from queue import Queue
    from types import SimpleNamespace

    from music_cli.controls import control

    events = Queue()
    events.put({"event": "file-loaded"})
    for value in (1.1, None):
        events.put({"event": "property-change", "name": "time-pos", "data": value})
    events.put({"event": "end-file", "reason": "error"})
    ipc = SimpleNamespace(events=events, send=lambda *args: None)
    player = SimpleNamespace(ipc=ipc, proc=SimpleNamespace(poll=lambda: None))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(MusicError, match="interrupted"):
        control(player, TRACK, AUDIO, pipe=True)


@pytest.mark.parametrize("stall", [False, True])
def test_rejected_or_stalled_pipe_refreshes_in_real_player(
    tmp_path, monkeypatch, stall, capsys
):
    import shutil
    import wave

    from music_cli import controls
    from music_cli.config import Settings
    from music_cli.storage import database

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    path = tmp_path / "sample.wav"
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(bytes(16000))
    script = tmp_path / "source.py"
    script.write_text(
        "import sys, time, pathlib\n"
        "if '--load-info-json' in sys.argv:\n"
        "    time.sleep(60 if sys.argv[2]=='True' else 0)\n"
        "    sys.exit(1)\n"
        "sys.stdout.buffer.write(pathlib.Path(sys.argv[1]).read_bytes())\n"
    )

    def command(uid):
        return [
            sys.executable,
            str(script),
            str(path),
            str(stall),
            "--dump-single-json",
            "watch",
        ]

    monkeypatch.setattr(streams, "command", command)
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    monkeypatch.setattr(controls, "PIPE_START_TIMEOUT", 2.0)
    cfg = Settings()
    cfg.playback.transport = "pipe"
    monkeypatch.setattr(playback, "settings", lambda: cfg)

    class Source(Provider):
        name = "ytmusic"
        capabilities = frozenset({"play"})

        async def formats(self, t, download=False):
            return [AUDIO]

    processes = []
    real = subprocess.Popen

    def capture(*args, **kwargs):
        proc = real(*args, **kwargs)
        processes.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", capture)
    assert playback.run_queue(Registry(ytmusic=Source()), [TRACK], "best") == "finished"
    assert len(processes) == 4 and all(p.poll() is not None for p in processes)
    assert "--load-info-json" in processes[0].args and "watch" in processes[2].args
    with database() as db:
        assert db.execute("SELECT COUNT(*) FROM play_history").fetchone()[0] == 1
    out = capsys.readouterr()
    assert "secret" not in out.err + out.out


def test_timing_summary_is_opt_in_and_scoped(monkeypatch, capsys):
    from music_cli import timing

    clock = iter([0, 0.25, 2, 2.25, 3, 4, 5, 6])
    monkeypatch.setattr(timing, "monotonic", lambda: next(clock))
    with timing.measure(False):
        timing.mark("lookup")
    assert not capsys.readouterr().err
    with timing.measure(True):
        for stage in (
            "lookup",
            "resolved",
            "pipe-reuse",
            "start-error",
            "pipe-fresh",
            "playing",
            "playing",
        ):
            timing.mark(stage)
    timing.mark("direct")
    out = capsys.readouterr()
    assert not out.out and out.err.strip() == (
        "Startup · lookup 0.25s · resolved 2.00s · pipe-reuse 2.25s · "
        "start-error 3.00s · pipe-fresh 4.00s · playing 5.00s"
    )


def test_timing_failure_excludes_track_details(capsys):
    from music_cli import timing

    with pytest.raises(ValueError), timing.measure(True):
        timing.mark("lookup")
        raise ValueError("private recording https://example.org/secret")
    out = capsys.readouterr()
    assert "failed" in out.err and "private" not in out.err and "secret" not in out.err


def test_interactive_render_emits_only_once(capsys):
    from contextvars import copy_context

    from music_cli import timing

    with timing.measure(True):
        timing.mark("lookup")
        copy_context().run(timing.mark, "playing")
    out = capsys.readouterr()
    assert out.err.count("Startup") == 1 and "stopped" not in out.err


def test_background_deadline_bounds_resolver(monkeypatch):
    from types import SimpleNamespace

    from music_cli import remote

    server = SimpleNamespace(start_limit=14.0)
    token = remote.service.set(server)
    monkeypatch.setattr(remote, "time", SimpleNamespace(monotonic=lambda: 10.0))
    seen = []

    def run(*a, **kw):
        seen.append(kw["timeout"])
        return SimpleNamespace(stdout=b'{"id":"12345678901"}')

    monkeypatch.setattr(subprocess, "run", run)
    try:
        streams.resolve("12345678901")
        server.start_limit = 9.0
        with pytest.raises(MusicError, match="timed out"):
            streams.resolve("12345678901")
        server.start_limit = None
        streams.resolve("12345678901")
    finally:
        remote.service.reset(token)
    assert seen == [4, 45]


def test_loaded_without_progress_keeps_worker_deadline():
    from music_cli.remote import Service
    from music_cli.state import State

    server = object.__new__(Service)
    server.start_limit = 0
    state = State(loaded=True)
    server.poll(state, None, None)
    assert state.outcome == "quit"
