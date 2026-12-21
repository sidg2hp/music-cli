import os
import tomllib
from pathlib import Path
from typing import Annotated, Literal

import tomli_w
import typer
from pydantic import BaseModel, ConfigDict, Field

from .paths import folder
from .ui import notice


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Gain = Annotated[int, Field(ge=-12, le=12)]


class Playback(Strict):
    volume: int = Field(default=80, ge=0, le=100)
    quality: str = Field(
        default="ask", pattern=r"^(ask|best|lossless|high|low|medium|[1-9][0-9]*k)$"
    )
    resume: bool = True
    notifications: bool = False
    gapless: bool = False
    preload: bool = True
    auto_lyrics: bool = False
    transport: Literal["auto", "pipe"] = "auto"
    equalizer: Literal[
        "flat",
        "bass",
        "voice",
        "bright",
        "balanced",
        "bass-boost",
        "treble-boost",
        "smooth",
        "custom",
    ] = "flat"
    eq_gains: tuple[Gain, Gain, Gain] = (0, 0, 0)


class Search(Strict):
    limit: int = Field(default=15, ge=1, le=100)
    directories: list[str] = []
    experimental: bool = True
    archive: bool = True
    audius: bool = False
    subsonic: bool = False
    plugins: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{1,31}$")]] = []


class Download(Strict):
    directory: str = "~/Music/music-cli"
    format: Literal["original", "mp3", "flac", "alac", "aac", "m4a", "opus", "ogg", "wav"] = (
        "original"
    )
    embed_metadata: bool = True
    embed_artwork: bool = True


class Interface(Strict):
    theme: Literal["night", "ember", "paper", "mono"] = "night"
    artwork: bool = True
    ascii: bool = False


class Settings(Strict):
    interface: Interface = Interface()
    playback: Playback = Playback()
    search: Search = Search()
    download: Download = Download()
    colors: bool = True
    save_history: bool = True


def path() -> Path:
    return folder("config") / "config.toml"


def settings(env=True) -> Settings:
    data = tomllib.loads(path().read_text("utf8")) if path().exists() else {}
    if env:
        for section, key in (
            ("playback", "volume"),
            ("playback", "quality"),
            ("download", "directory"),
            ("search", "limit"),
        ):
            if value := os.getenv(f"MUSIC_{key.upper()}"):
                data.setdefault(section, {})[key] = value
    return Settings.model_validate(data)


def config(
    action: Annotated[str, typer.Argument()] = "show",
    key: Annotated[str, typer.Argument()] = "",
    value: Annotated[str, typer.Argument()] = "",
):
    """Show, init, locate (path) or set a dotted preference."""
    if action == "path":
        notice(str(path()))
        return
    if action == "show":
        typer.echo(tomli_w.dumps(settings().model_dump()))
        return
    if action == "init" and not path().exists():
        data = Settings().model_dump()
    elif action == "set":
        data = settings(False).model_dump()
        parent, _, field = key.rpartition(".")
        target = data.get(parent) if parent else data
        if (
            not isinstance(target, dict)
            or isinstance(target.get(field), dict)
            or field not in target
        ):
            raise typer.BadParameter("Unknown preference")
        target[field] = (
            tomllib.loads("x=" + value)["x"]
            if isinstance(target[field], (list, tuple))
            else value
        )
    else:
        raise typer.BadParameter("Use show, path, init (new file only) or set KEY VALUE")
    write_settings(Settings.model_validate(data))
    notice(str(path()))


def write_settings(cfg: Settings):
    encoded = tomli_w.dumps(cfg.model_dump())
    path().with_suffix(".tmp").write_text(encoded, "utf8")
    path().with_suffix(".tmp").replace(path())
