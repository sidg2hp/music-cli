from dataclasses import dataclass, field


@dataclass(frozen=True)
class Media:
    codec: str
    url: str = field(repr=False)
    kbps: int = 0
    rate: int = 0
    bits: int = 0
    channels: int = 0
    height: int = 0
    estimated: bool = False
    user_agent: str = field(default="", repr=False)
    format_id: str = ""
    ext: str = ""

    @property
    def lossless(self):
        return self.codec in {"flac", "alac", "wav", "aiff"} or self.codec.startswith("pcm_")


@dataclass
class Track:
    id: str
    title: str
    artist: str = ""
    album: str = ""
    year: str = ""
    number: int = 0
    disc: int = 1
    duration: int = 0
    link: str = ""
    artwork: str = ""
    genre: str = ""
    kind: str = "track"
    license_url: str = ""
    album_id: str = ""

    def label(self):
        length = f"{self.duration // 60}:{self.duration % 60:02}" if self.duration else ""
        return " · ".join(
            filter(
                None,
                [self.title, self.artist, self.album, self.year, length, self.id.split(":")[0]],
            )
        )


@dataclass
class Album(Track):
    kind: str = "album"
    tracks: list[Track] = field(default_factory=list)
