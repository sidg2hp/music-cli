# music-cli

A keyboard-driven music player for your terminal. Search public streams or
your local library, play a full album, or build a mix around the song you’re
hearing without interrupting playback.

```sh
music "Clair de lune" --source ytmusic --first --quality best
```

Press **Shift+M** to queue related tracks, **Shift+A** to start the album
from track one, or **l** to show synced lyrics when available. Press **q**
to quit.

[Installation](docs/installation.md) · [Commands](docs/commands.md) · [Settings](docs/configuration.md) · [Providers](docs/providers.md) · [Changelog](CHANGELOG.md)

## Install

Install the development preview from `main`. You’ll need Git,
[uv](https://docs.astral.sh/uv/), Python 3.12+, mpv and FFmpeg (including
ffprobe). For YouTube Music playback, also install Node.js 22+ or Deno 2.3+.
See the [platform guide](docs/installation.md) for Linux, macOS, Windows
and WSL2.

```sh
git clone https://github.com/sidg2hp/music-cli.git
cd music-cli
uv tool install .
music doctor
music
```

Type a title and artist, choose a recording with the arrow keys and press
Enter. If multiple audio formats are available, choose one or use
`--quality best` to skip that menu. Add `--first` to skip the recording
picker too. If a title matches a command, use `music play "radio"`.

If your shell can’t find `music`, run `uv tool update-shell` and open a new
terminal. To update an existing installation, run `git pull --ff-only` on
`main` and then `uv tool install --reinstall .` from the checkout.

## Choose what plays next

| Command | What happens |
| --- | --- |
| `music search "Clair de lune" --limit 5` | List matches without starting playback. |
| `music mix "Clair de lune" --first` | Play the first match and up to 25 related songs, then stop. |
| `music radio "Clair de lune" --first` | Play a mix and reshuffle the same pool after each pass. |
| `music album "Clair de lune" --from-track` | Choose a recording and play its linked album in order. |
| `music album "Piano Nights"` | Choose an album by title and start at track one. |
| `music tui "Clair de lune"` | Open the full-screen player. |
| `music resume` | Continue the last saved queue. |

Add `--list-only` to `mix`, `radio` or `album` to preview the queue. These
commands use your saved audio quality. If it’s set to `ask`, they choose
the best available format automatically. Pass `--quality ask` in the
foreground to choose formats per track.

## Player controls

| Key | Action |
| --- | --- |
| Space / `m` | Pause or resume / mute |
| ← / → | Seek 5 seconds, or hold Shift to seek 30 seconds |
| ↑ / ↓ | Adjust volume |
| `n` / `p` | Next / previous track |
| `a` / Tab | Add a song / edit the queue |
| Shift+M / Shift+A | Replace the queue with a mix / start the current album |
| `r` / `s` | Cycle repeat modes / toggle shuffle |
| `l` | Toggle lyrics above a single playback status line |
| `e` / Shift+E | Cycle EQ presets / choose a preset |
| `f` / `d` | Save a favorite / choose an export format |
| `v` / `x` | Switch video when available / toggle the full-screen local spectrum |
| `h` / Esc / `q` | Help / back from a song search / quit |

### Equalizer and lyrics

Keyboard EQ changes last for the current queue. Run `music eq` to see your
default and saved custom gains. Choosing a preset from the command line
saves it for future sessions.

```sh
music eq smooth
music eq custom --bass 4 --mid 0 --treble -2
music eq flat
```

Other [presets](docs/configuration.md#equalizer) include `bass-boost`,
`balanced`, `treble-boost` and `voice`. Each custom band accepts an integer
from −12 to +12 dB. Omitted bands reset to zero.

For local audio, put a timestamped `song.lrc` beside `song.flac`. Use
`music lyrics ./song.flac` to print a matching LRC or plain text file.
For streams, pressing **l** requests synced lyrics from LRCLIB. YouTube
Music tracks can also use timestamps from the recording itself. Matches
aren’t guaranteed. Run `music config set playback.auto_lyrics true` to
enable automatic lookup for supported streams.

## Sources and local files

New profiles search YouTube Music and the Internet Archive alongside
configured local folders. Run `music providers` to see which sources are
enabled. Use `--source ytmusic` to search only YouTube Music.
If an older profile has YouTube Music disabled, run
`music config set search.experimental true` to enable it.

Play a file directly or configure a folder and restrict a search to it.

```sh
music play ./song.flac
music config set search.directories '["~/Music"]'
music play "song title" --source local
```

To keep unscoped searches local on a fresh profile, disable both online
sources with `music config set search.experimental false` and
`music config set search.archive false`.

Public YouTube Music playback requires no login or developer key.
Availability varies by region and recording. Public Spotify links use
metadata to find recordings on YouTube Music, so versions can differ.
See [shared links and other providers](docs/providers.md) and
[playlist imports](docs/commands.md#public-spotify-playlists-and-albums).

## Background playback and playlists

Start one background queue per profile and control it from another terminal
under the same user account.

```sh
music radio "Clair de lune" --source ytmusic --first --background
music now
music volume 50
music sleep 30m
```

Use `music pause`, `music unpause` or `music stop` to control the
[background player](docs/commands.md#background-player). To save a
[playlist](docs/commands.md#playlists-and-discovery) of local files, start
with a recording on disk.

```sh
music playlist create "Night shift"
music playlist add "Night shift" ./song.flac
music playlist play "Night shift"
music playlist export "Night shift" ./night.m3u8
```

Use `music video ./concert.mp4` for local video. To export a recording,
try `music download ./song.wav --format flac --output ~/Music`. Only export
recordings when the source and license permit it. YouTube Music exports
are disabled. Converting lossy audio to FLAC can’t recover lost detail.

## How playback works

Python manages search, the queue and terminal input. It controls mpv over
JSON IPC and uses playback events to update the display and sync lyrics.
When you press **Shift+M**, a worker looks up related songs while mpv keeps
playing. The player applies the new queue only if the original track is
still current and the lookup succeeded.

For YouTube Music, yt-dlp resolves temporary stream URLs. The player can
look up the next track in advance and keeps those URLs in memory. If direct
playback fails, it can pipe audio through yt-dlp to mpv. Seeking may be
limited in this mode.

If playback stalls at 0:00, run `music doctor --audio` for a one-second
local test tone. To see when search, stream resolution and playback startup
finish, add `--timings` to a foreground command.

```sh
music play "Clair de lune" --source ytmusic --first --quality best --timings
```

See [startup timings](docs/commands.md#diagnose-a-slow-start) and
[Ubuntu troubleshooting](docs/installation.md#ubuntu-playback-stops-at-000).

## Development and privacy

Run `uv sync --locked`, then `uv run music` to try the checkout or
`make check` to run formatting, linting, type checks and tests.
See [Contributing](CONTRIBUTING.md) and the [roadmap](docs/roadmap.md).

The CLI has no telemetry. Online providers receive search and media
requests. Use `--private` to skip automatic history, resume checkpoints
and online lyrics. Private playback can still contact online providers.

No software license has been selected. Third-party tools and recordings
have their own terms.
