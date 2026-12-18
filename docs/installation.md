# Installation

Use Python 3.12 or newer with uv. Install mpv for playback, and FFmpeg
(including ffprobe) for downloads and conversion. From a checkout run
`uv tool install .` and then `music doctor`. Run `uv tool update-shell` if
uv reports that the tool directory is outside PATH.

## Public music playback

Install [Node.js](https://nodejs.org/en/download/) 22 or newer or
[Deno](https://deno.com/) 2.3 or newer on PATH for the
[yt-dlp JavaScript runtime](https://github.com/yt-dlp/yt-dlp/wiki/EJS).
Check `node --version` or `deno --version` in the terminal running music-cli.
The Python dependencies include ytmusicapi, yt-dlp and the matching EJS package.
If upgrading from the catalogue preview run `uv tool install --reinstall .`
and `music config set search.experimental true`.

## Windows and Git Bash

In PowerShell install the media tools and uv:

```powershell
winget install -e --id astral-sh.uv
winget install -e --id mpv-player.mpv-CI.MSVC
winget install -e --id Gyan.FFmpeg
```

Restart the terminal and use native Python in Git Bash. If MinTTY does
not expose a Windows console, use `winpty music.exe` or run Git Bash in
Windows Terminal. Use quoted paths and forward slashes in TOML.

## Linux and WSL2

On Ubuntu or Debian run `sudo apt install mpv ffmpeg`. On Arch use
`sudo pacman -S mpv ffmpeg`. Fedora users need packages providing mpv
and the desired FFmpeg encoders. Install uv inside the same environment.

In WSL2 install all three Linux tools inside the distribution. For WSLg
check `echo "$PULSE_SERVER"` for audio and `echo "$WAYLAND_DISPLAY"`
for video. A headless SSH session cannot open a graphical player.
See [WSLg setup](https://learn.microsoft.com/windows/wsl/tutorials/gui-apps).

## macOS

Run `brew install uv mpv ffmpeg`, then install the CLI as above.
Use `command -v mpv ffprobe ffmpeg music` to verify PATH.

## Ubuntu playback stops at 0:00

Run `music doctor --audio` at a comfortable volume. It uses mpv to play a
one-second local tone without network access. If you hear nothing, check
Ubuntu Sound settings, the selected output device and mute state.
The test reports whether mpv finished and cannot confirm audible sound.
The optional Jamendo ID and Audius setting do not affect YouTube playback.

When the tone works, try a single public track.

```sh
music play "Led Zeppelin Stairway to Heaven" --source ytmusic --first --quality best
```

With best quality, the player tries another available codec if direct playback
fails. It can then stream the original selection through yt-dlp to mpv without
saving an audio file. To skip direct playback while testing, run

```sh
music config set playback.transport pipe
music play "Seedhe Maut Natkhat" --source ytmusic --first --quality best
music config set playback.transport auto
```

Piped playback can limit seeking and resume. If both paths fail, include
`music --version`, `music doctor`, `mpv --version`, and the short mpv error
in a report. Never paste signed stream URLs, cookies or credentials.
