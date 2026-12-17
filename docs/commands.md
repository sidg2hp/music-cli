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
