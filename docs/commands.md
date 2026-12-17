# Command reference

Run `music COMMAND --help` for flags. Quote multiword titles. Use `music play`
when a title matches a command name. Running `music` prompts for a query.

| Task | Example |
| --- | --- |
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
