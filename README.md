# music-cli

Find a song, choose an available audio format and press Enter. Stay in the
terminal to listen, queue an album or export a recording.

**Preview for review** · [Installation](docs/installation.md) · [Commands](docs/commands.md) · [Providers](docs/providers.md) · [Roadmap](docs/roadmap.md)

```console
$ music search piano --source archive --limit 1
01. Speck - Stars (Reprise) · Speck · [GV-275] Speck - 2014, Piano Nights #3 ·
2014 · 1:50 · archive  archive:gv275:01.Speck-Starsreprise.mp3
https://archive.org/details/gv275
```

Results change over time. The example comes from [Speck's Piano Nights #3](https://archive.org/details/gv275).

## Try it

Install [uv](https://docs.astral.sh/uv/), mpv and FFmpeg.
For YouTube Music, also install Node.js 22+ or Deno 2.3+. Python 3.12 or newer
is required. The preview is available from the repository.

```sh
git clone https://github.com/sidg2hp/music-cli.git
cd music-cli
uv tool install .
music doctor
music config set search.experimental true
music "Led Zeppelin Stairway to Heaven" --first --quality best
```

From a development checkout, use `uv run music` instead of `music`.
The [platform guide](docs/installation.md) covers Linux, macOS, Windows Git Bash and WSL2.

## Listen

Play a song, a one-pass mix, a continuous station or the full album containing a song.

```sh
music "Darzi Rog" --first --quality best
music mix "Darzi Rog" --first
music radio "Darzi Rog" --first
music album "Darzi Rog" --from-track --first
music album "Darzi Awaaz" --first
```

While listening, press **M** to build a mix around the current song or **A**
to start its album at track one. Press **l** for the current lyric above a
single status line. Press **E** to choose an equalizer preset or **e** to
cycle through them. Use **h** for help.

```sh
music eq
music eq bass-boost
music eq balanced
music eq treble-boost
music eq smooth
music eq custom --bass 4 --mid 1 --treble -2
music eq flat
```

Each preset command saves a new default. Keyboard changes last for the queue.
See [EQ settings](docs/configuration.md#equalizer) for the available controls.

### More ways to play

```sh
music "Seedhe Maut Natkhat" --first --quality best
music album "https://open.spotify.com/album/44Ig8dzqOkvkGDzaUof9lK" --list-only
music playlist spotify "Daily mix" "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M" --limit 5
music config set playback.auto_lyrics true
```

Search favors the requested artist and demotes likely covers, karaoke, live
performances and remixes unless requested. This uses metadata and can miss
alternate recordings. Verify the credits when a specific version matters.
For playback stuck at 0:00, see [Ubuntu troubleshooting](docs/installation.md#ubuntu-playback-stops-at-000).

```sh
music album "Piano Nights" --quality best
music play ./recording.flac
music video ./concert.mp4
music resume
```

New profiles search YouTube Music and the Internet Archive alongside local files.
Use `--source ytmusic` to search music releases only. Omit `--first` to pick a
specific album version. Public playback needs no login or developer key.
Availability varies by region and recording. See [provider details](docs/providers.md).

For an offline library, set local folders and turn off Archive queries.
Leave other network providers disabled.

```sh
music config set search.directories '["~/Music"]'
music config set search.archive false
music config set search.experimental false
music play "song title" --source local
```

| Key | Player action |
| --- | --- |
| Space · m | Pause or resume · mute |
| ← → · Shift + ← → | Seek 5 or 30 seconds |
| ↑ ↓ | Volume |
| n · p | Next · previous |
| a · Tab | Add a song · manage queue |
| r · s | Repeat mode · shuffle |
| M · A | Start a mix · play the whole album |
| e · E · l | Cycle EQ · select EQ · toggle lyrics |
| f · d | Favorite · choose export format |
| v | Cycle video on the same recording when available |
| h · Esc · q | Help · back from a single-track session · quit |

## Choose a music source

Run `music providers` to see enabled sources and their capabilities.
For public Audius tracks, run `music config set search.audius true` and
then `music play piano --source audius`. The [provider guide](docs/providers.md)
also covers personal Subsonic libraries and opt-in Python plugins.

## Open the full-screen player

```sh
music tui "piano"
music tui --album "Piano Nights" --quality best
music tui --playlist "My mix"
```

Press Space to pause, Tab to edit the queue, **e** to cycle equalizers,
**x** for a local spectrum or **?** for help. Press **q** to quit.
Regular playback keeps its compact view. See [display and audio settings](docs/configuration.md).

## Listen in the background

```sh
music config set search.experimental true
music "Led Zeppelin Stairway to Heaven" --first --quality best --background
music now
music pause
music unpause
music volume 50
music sleep 30m
music stop
```

Close the launching shell and use another terminal under the same user
account. One background queue can run per profile. See the
[control guide](docs/commands.md#background-player) for album navigation,
private mode and desktop integrations.

## Keep a collection

```sh
music playlist create "Night shift"
music playlist add "Night shift" ./recording.flac
music playlist play "Night shift" --background
music playlist export "Night shift" ./night.m3u8
music stats --month
```

Try `music artist "Speck"`, `music similar "piano"` or
`music radio "piano" --once` to explore related songs. During playback
press **l** to follow a local recording's matching LRC file.
See the [playlist and discovery guide](docs/commands.md#playlists-and-discovery).

## Save a recording

```sh
music download "piano" --format ask
music download ./recording.wav --format flac --output ~/Music
```

Use downloads only when permitted by the source and the recording's license.
The default keeps the original encoding. Converting a lossy file to FLAC
cannot recover discarded detail. The player warns before conversion.

## Development

[Contributing](CONTRIBUTING.md) · [Architecture](docs/architecture.md) · [Settings](docs/configuration.md) · [Changelog](CHANGELOG.md)

No software license has been selected. Third-party tools and recordings have
their own terms. This preview has no telemetry. Online search terms and media
requests go to the selected providers.
