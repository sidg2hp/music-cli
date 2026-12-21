# Changelog

## 0.8 preview

- Add named EQ presets, a custom three-band curve and a live chooser.
- Put lyrics above one status row in both player views.
- Start a mix or the entire album from a song. Use YouTube Music radio when available.
- Improve ambiguous title search and fall back to recording-specific timed lyrics.

- Reuse the selected format for forced YouTube Music pipe playback and retry a failed start once with a fresh lookup.
- Add `music play --timings` for foreground startup diagnostics.
- Bound background stream resolution and wait for piped playback to advance before reporting success.

## 0.7 preview

- Added automatic audio fallback, playback diagnostics and an offline tone test.
- Added one-track lookahead, cover ranking, public Spotify album and playlist matching and optional synchronized lyrics.

## 0.6 preview

- Play public YouTube Music tracks, albums and compatible videos with mpv.
- Accept public Spotify track links and YouTube watch links.
- Added `--first` for top-result playback. New profiles include YouTube Music in searches.

## 0.5 preview

- Added optional Audius streaming and Subsonic song and album playback.
- Added provider discovery via `music providers` and opt-in Python entry points.

## 0.4 preview

- Added optional `music tui` with responsive queue, artwork, themes and ASCII controls.
- Added a local FFmpeg spectrum, live equalizer presets and opt-in local gapless playback.

## 0.3 preview

- Save ordered playlists and exchange local tracks in M3U8 format.
- Browse artists, find related music and play a shuffled radio queue.
- Display timed local lyrics and inspect monthly listening counts.

## 0.2 preview

- Run an audio queue in the background and control it from another shell.
- Schedule a sleep timer, opt into notifications and use supported media keys.

## 0.1.0 · Unreleased

- Search local recordings and Creative Commons netlabel releases. Optional
  Jamendo integration and experimental YouTube Music links.
- Play through mpv with keyboard controls, ordered album queues, repeat,
  shuffle, favorites, session resume and private listening.
- Choose source formats and export eligible tracks with FFmpeg, metadata
  and lossy conversion warnings.
- Build Python distributions and run checks on Linux, macOS and Windows.

See [remaining release checks](docs/roadmap.md).
