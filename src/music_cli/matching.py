"""Conservative metadata heuristics. Never certify a recording's provenance."""

import re

from .models import Track


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


ALTERNATES = re.compile(
    r"\b(cover|tribute|karaoke|instrumental|nightcore|slowed|sped up|remix|live|re recorded)\b"
)


def preference(query: str, track: Track):
    terms = normalize(query)
    artist = normalize(track.artist)
    requested = set(ALTERNATES.findall(terms))
    markers = set(ALTERNATES.findall(normalize(f"{track.title} {track.artist} {track.album}")))
    artist_match = bool(artist and artist != terms and f" {artist} " in f" {terms} ")
    return (bool(markers - requested), not artist_match, bool(requested - markers))
