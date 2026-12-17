# Settings

Run `music config init` once, `music config path` to locate the TOML file and
`music config show` for effective settings. A config file is optional.
Use `music config set playback.quality best` to skip the quality menu.

```toml
colors = true
save_history = true

[playback]
volume = 80
quality = "ask"
resume = true
notifications = false

[search]
limit = 15
directories = []
archive = true
experimental = false

[download]
directory = "~/Music/music-cli"
format = "original"
embed_metadata = true
embed_artwork = true
```

Explicit options take precedence over environment overrides, saved settings
and defaults. Supported overrides are MUSIC_VOLUME, MUSIC_QUALITY,
MUSIC_DIRECTORY (downloads), MUSIC_LIMIT and NO_COLOR. MUSIC_HOME isolates
configuration, data, logs and cache. Keep JAMENDO_CLIENT_ID outside TOML.

Private sessions suppress automatic history, resume checkpoints and artwork
caching. They still contact configured online providers. Explicit favorites
and exports are saved. Use the local source for offline playback.
