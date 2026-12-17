from music_cli.paths import folder


def test_paths(tmp_path):
    for kind in ("config", "data", "cache", "state"):
        assert folder(kind) == tmp_path / kind
