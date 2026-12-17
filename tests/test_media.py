import json
import os
import shutil
import subprocess
import sys
import wave

import pytest


@pytest.mark.skipif(not shutil.which("mpv"), reason="requires mpv")
def test_play_resume_private(tmp_path):
    p = tmp_path / "tone with spaces.wav"
    with wave.open(str(p), "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", ""))
        w.writeframes(bytes(12000))

    def run(*args):
        result = subprocess.run(
            [sys.executable, "-m", "music_cli", *args],
            env={**os.environ, "MUSIC_NULL_AUDIO": "1", "PYTHONUTF8": "1"},
            capture_output=True,
            timeout=22,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout

    run(str(p))
    run("resume")
    run(str(p), "--private")
    assert len(json.loads(run("history", "--json"))) == 2
