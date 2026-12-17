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
