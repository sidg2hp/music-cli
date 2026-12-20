# Command reference

Run `music COMMAND --help` for flags. Quote multiword titles. Use `music play`
when a title matches a command name. Running `music` prompts for a query.

| Task | Example |
| --- | --- |
| Play the first match | `music "Led Zeppelin Stairway to Heaven" --source ytmusic --first --quality best` |
| Search | `music search piano --limit 5 --json` |
| Find albums | `music search piano --kind album` |
| Inspect an ID | `music info archive:gv275` |
| Play a recording | `music archive:gv275:01.Speck-Starsreprise.mp3 --quality best` |
| List tracks | `music album archive:gv275 --list-only` |
| Shuffle and repeat | `music album archive:gv275 --shuffle --repeat queue` |
| Play an available local video | `music video ./show.mp4 --resolution best` |
| Convert to MP3 | `music download ./song.wav --format mp3 --bitrate 192k` |
| Export ordered tracks | `music download archive:gv275 --album --quality best --retry` |
| Private session | `music ./song.wav --private` |
| Listening history | `music history --limit 5 --json` |
| Favorites | `music favorites add ID`, `music favorites`, `music favorites remove ID` |
| Continue last session | `music resume` |
| Cleanup | `music cache info`, `music cache clear`, `music history clear` |
| Diagnostics | `music doctor --json` |

For a shared song title, include the artist, e.g. `music "Darzi Rog" --first --quality best`.
When multiple artists match the title exactly, YouTube Music search also tries
the title with “indie” and includes up to two new exact matches from other artists.
For a specific recording you can always use its ID.

The picker accepts arrows, Enter, shortcuts 1–9 and Esc. For noninteractive
playback pass an exact ID and `--quality best`. Media links and credentials
are excluded from session checkpoints. History contains titles and local paths.

Quality options include ask, best (first provider format), high, medium, low,
lossless and exact known rates such as 128k. A tilde marks estimated rates.
Actual source provenance may be unknown. An unavailable quality returns an error.

Exports support original, flac, wav, mp3, alac, aac, m4a, opus and ogg.
AAC and ALAC use M4A containers. Encoders depend on the FFmpeg build.
Use `--allow-lossy-conversion` only to acknowledge an intentional conversion.
Files use artist and album subfolders. Existing names are skipped. The output
filesystem must support hard links for atomic completion.

Search and history JSON are arrays. Doctor returns a map of capability checks.
Application failures return exit code 1 and JSON diagnostics on stderr in JSON
mode. CLI syntax errors use Typer's standard exit code 2.

## Diagnose a slow start

Run a foreground track with an exact ID and explicit quality to exclude picker delays.

```sh
music play ytmusic:track:iXQUu5Dti4g --quality best --timings
```

The optional summary on stderr shows seconds since lookup began. Each number
is cumulative. Subtract adjacent numbers to estimate the time between stages.
The summary excludes program initialization. Waiting at a picker counts toward
the next stage. It reports the first foreground start only.

- `lookup` marks the end of the title search or ID lookup.
- `resolved` means the player has the available formats.
- `direct` passes a stream to mpv. `pipe-reuse` passes the selected format to
  yt-dlp in memory. `pipe-fresh` asks yt-dlp to fetch the format again.
- `start-error` marks a failed attempt. The player can try another transport.
- `playing` means mpv reported a positive position. Check the output device
  if you hear nothing. `stopped` or `failed` means startup ended before that point.

If lookup or resolution is slow, check network access and run `music doctor`.
If most of the wait comes after transport selection, compare the two
[transport settings](configuration.md). The timing summary omits titles and
stream URLs. Normal player output still includes track details.

## Background player

Use `music play QUERY --background` or `music album QUERY --background --shuffle`.
The picker runs before detaching. The worker uses best available quality when
the preference is ask. Video and link-only providers cannot run in the background.

| Command | Effect |
| --- | --- |
| `music now --json` | Current title, artist, status, position, duration, volume and remaining sleep seconds |
| `music pause`, `music unpause`, `music toggle` | Control the running player |
| `music next`, `music previous` | Move within the queue |
| `music volume 42` | Set mpv volume between 0 and 100 |
| `music sleep 45s`, `music sleep 1h` | Stop after a duration up to 24 hours, including time paused |
| `music sleep off` | Cancel the timer |
| `music stop` | End playback and shut down the worker |

`music resume` restores a saved session in the foreground. To continue a
paused background worker use `music unpause`. Use the same MUSIC_HOME in
each shell. The worker uses authenticated local JSON messages over a Unix
socket or a Windows named pipe. No TCP port is opened. Do not share the
player state directory. Stop playback before upgrading an installation.

### Desktop controls

On macOS and Windows, mpv receives system media keys when supported by the
desktop. Next and previous keys are routed to the CLI queue. On Linux,
optionally install [mpv-mpris](https://github.com/hoyon/mpv-mpris) and set
`MUSIC_MPRIS_PLUGIN` to the absolute path of its trusted mpris.so file.
The plugin runs native code. Desktop controls apply to the current mpv
recording. Use the CLI for reliable queue navigation.

Enable track notifications with `music config set playback.notifications true`.
Linux uses notify-send and macOS uses osascript. Notifications default to off
and are suppressed by --private. Other system media displays may still show
metadata. WSLg and physical desktop media keys require manual verification.

## Playlists and discovery

Playlists live in your profile's SQLite database. They store ordered
recordings and stable provider IDs. A new stream is resolved at playback.
A recording can appear more than once.

```sh
music playlist create "Long walk"
music playlist add "Long walk" "piano" --source archive
music playlist add "Long walk" "archive:gv275" --album
music playlist list
music playlist show "Long walk"
music playlist remove "Long walk" 2
music playlist play "Long walk" --shuffle --background
music playlist delete "Long walk"
```

Positions start at one. Removing a song or deleting a list leaves files
on disk. A running queue is independent of later playlist edits.

`music playlist import NAME FILE.m3u8` reads local paths relative to the
playlist and creates a new list only if all entries are readable audio.
`music playlist export NAME FILE.m3u8` writes UTF-8 relative paths where
possible. Existing destinations and mixed online/local lists are refused.
Keep the music alongside the playlist when moving it to another machine.

## Mixes, radio and whole albums

```sh
music mix "Darzi Rog" --source ytmusic --first --limit 8 --list-only
music mix "Darzi Rog" --first
music radio "Darzi Rog" --first --background
music album "Darzi Awaaz" --source ytmusic --first --list-only
music album "Darzi Rog" --from-track --first
```

Omit `--first` to select a recording or edition. Use `--list-only` to inspect
the order before playing. These queues use the saved quality, choosing best
when the default is ask. Pass `--quality ask` explicitly for per-track choices.

- `mix` plays the seed followed by up to 25 related songs, then stops.
  `--limit` controls how many songs follow the seed, from 1 to 100.
- `radio` reshuffles the pool after each pass. Use `--once` for a single pass.
  YouTube Music song radio uses the seed ID to find recommendations, including
  other artists. If unavailable, the player looks for matching artist, genre
  and album on the same source. Local discovery uses the configured library.
  No listening history is sent. `music similar QUERY` lists metadata matches.
- `album` plays the available tracks in release order. With `--from-track`,
  start from a song title or ID. YouTube Music uses its linked release ID.
  Other album providers need matching album metadata and track membership.
  `music artist NAME` lists matching releases and songs.

During playback, **M** keeps the current track playing and replaces the queue
with that song and a new mix. **A** replaces the queue with the full album
starting at track one. Both turn shuffle and repeat off. They leave the old
queue intact if the lookup fails. Saved playlists are unchanged.

## Lyrics and listening counts

Place `song.lrc` or `song.txt` next to `song.flac`. Run
`music lyrics ./song.flac` to print the UTF-8 file. Press **l** in the
foreground player to toggle the current line. Both player views put the
lyric at the top and a single playback row underneath. Narrow terminals
drop optional details. Press **h** for controls. The online lyrics toggle
follows the current queue and resets when that session ends. LRC timestamps such as
`[00:15.25]` follow playback position and seeking. Plain text has no timing.
Local recordings always use sidecars. For streamed recordings press **l** to
look up synchronized lyrics on [LRCLIB](https://lrclib.net/docs). Enable
`music config set playback.auto_lyrics true` for automatic lookup during
interactive YouTube Music, Audius, Jamendo and Archive playback. The title
and artist are sent to LRCLIB. The client checks the duration within three
seconds and favors the same album. If LRCLIB has no timed match or is
unavailable, YouTube Music tracks also check the selected recording's own
timed lyrics using its video ID. During a long intro the player shows when
the first line starts. Private sessions suppress both online lookups.
Some recordings have no timed lyrics on either service.

`music stats --month --limit 5` counts recorded plays for the current local
calendar month. Omit `--month` for all history and add `--json` for scripts.
A play is a history record, including interrupted plays. Private sessions
create no records. Clearing history resets the counts and saved session
but preserves playlists and favorites.

## Public Spotify playlists and albums

```sh
music playlist spotify "Daily mix" "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M" --limit 5
music playlist show "Daily mix"
music album "https://open.spotify.com/album/44Ig8dzqOkvkGDzaUof9lK" --list-only
```

Imports use public embed metadata and YouTube Music searches without login.
They create a new local list with matched tracks in order, preserving duplicates.
Unmatched tracks are reported and skipped. Existing playlists are never replaced.
Only entries exposed in the public embed are visible. The default limit is
100 and can be lowered. Album URLs are matched by artist and release title.
The source may differ in track availability or edition. No Spotify audio or
account synchronization is involved.

## Full-screen playback

Run `music tui [QUERY]`, `music tui --album QUERY` or
`music tui --playlist NAME`. All three accept `--quality`. Song searches
also accept `--source`. Search and selection happen before the full-screen
view opens. Redirected input or output disables the interactive display.

| Key | Action |
| --- | --- |
| Space, m | Pause or resume, mute |
| Left, Right | Seek five seconds when possible, or thirty with Shift |
| Up, Down | Change volume by five points |
| n, p, r, s | Next, previous, repeat, shuffle |
| Tab, a | Edit the queue, add a track |
| f, d | Favorite, export |
| l, v | Toggle lyrics or available video |
| e, E, x | Cycle EQ, choose EQ, toggle local spectrum |
| M, A | Build a mix, start the full album |
| h or ?, Esc, q | Toggle help, go back, quit |

At 64 columns by 20 rows or larger, FFmpeg can display a color thumbnail
from a local cover image, embedded art or a provider image. The spectrum
uses short windows decoded by FFmpeg from the local file at the current
playback position. It shows the source before volume and equalizer changes.
It does not capture system sound or open another online stream.
