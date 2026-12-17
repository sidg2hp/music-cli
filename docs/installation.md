# Installation

Use Python 3.12 or newer with uv. Install mpv for playback, and FFmpeg
(including ffprobe) for downloads and conversion. From a checkout run
`uv tool install .` and then `music doctor`. Run `uv tool update-shell` if
uv reports that the tool directory is outside PATH.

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
