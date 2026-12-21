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
preload = true
transport = "auto"
auto_lyrics = false

[search]
limit = 15
directories = []
archive = true
experimental = true

[download]
directory = "~/Music/music-cli"
format = "original"
embed_metadata = true
embed_artwork = true
```

Unscoped searches in new profiles include YouTube Music. Existing profiles
with `experimental = false` keep that choice. Use `music config set search.experimental true`
to enable the provider or `--source local` for a local-only search.

Explicit options take precedence over environment overrides, saved settings
and defaults. Supported overrides are MUSIC_VOLUME, MUSIC_QUALITY,
MUSIC_DIRECTORY (downloads), MUSIC_LIMIT and NO_COLOR. MUSIC_HOME isolates
configuration, data, logs and cache. Keep JAMENDO_CLIENT_ID outside TOML.

Private sessions suppress automatic history, resume checkpoints and artwork
caching. They still contact configured online providers. Explicit favorites
and exports are saved. Use the local source for offline playback.

## Full-screen display and playback

```sh
music config set interface.theme ember
music config set interface.artwork false
music config set interface.ascii true
music config set playback.equalizer voice
music config set playback.gapless true
```

- Themes include night (default), ember, paper and mono. NO_COLOR forces mono.
- Artwork defaults to on. Mono and ASCII mode both hide it. ASCII mode
  defaults to off and replaces graphical controls with plain characters.
- Gapless playback defaults to off. With ask or best quality, consecutive
  local tracks share an mpv process and preload the next file. Online tracks
  load separately. Skipping, queue edits and changes in audio format can
  interrupt the transition.

- Set playback.preload to false to disable speculative lookup of the next
  YouTube Music recording. A single set of stream URLs is kept in memory
  for at most ten minutes of reuse. A changed queue or failure falls back to
  normal lookup. This does not make online playback gapless.
- Set playback.transport to pipe to skip direct YouTube audio playback.
  This reuses the selected HTTPS format in memory. If it fails before playback
  advances, yt-dlp makes one fresh attempt with the same format ID. Missing
  format metadata can require starting with the fresh lookup. Each pipe attempt
  allows 20 seconds for initial progress after mpv starts. Pausing suspends this
  timeout. Background startup also has a 35-second worker deadline.
  The default auto mode preserves seeking where possible and still uses a
  fresh lookup after direct playback fails. Piped playback can limit seeking.
- Set playback.auto_lyrics to true to request synchronized lyrics automatically
  for supported public streams. This contacts LRCLIB. See the command reference.

## Equalizer

Run `music eq` to see the default and saved custom gains. Use `music eq smooth`
to change the default for future players. Press **e** to cycle or **E** to
pick a preset while listening. These keyboard changes apply to the current
queue. The player lowers the input level before boosting frequencies.

| Preset | Sound |
| --- | --- |
| `flat` | Bypass EQ, the default |
| `bass-boost` | +6 dB at 100 Hz |
| `balanced` | +2 dB at 100 Hz and 8 kHz |
| `treble-boost` | +5 dB at 8 kHz |
| `smooth` | +2 dB bass, +1 dB mids and −3 dB treble |
| `voice` | +3 dB at 2.2 kHz |
| `custom` | Load the saved three-band curve |

Set a custom curve with `music eq custom --bass 4 --mid 0 --treble -2`.
Each gain is an integer between −12 and +12 dB at 100 Hz, 1 kHz and 8 kHz
respectively. When setting gains, omitted bands are zero. The older `bass`
and `bright` settings still work. EQ affects playback only.
