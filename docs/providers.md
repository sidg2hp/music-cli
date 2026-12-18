# Provider guide

| Name | Requirements | Capabilities |
| --- | --- | --- |
| local | File path or configured directories | Playback, video, albums, export |
| archive | Internet connection | Creative Commons netlabel tracks, album listings, playback and export |
| audius | Enable search.audius | Public song search and streaming |
| subsonic | Enable search.subsonic and set server credentials | Song and album search, original streams |
| jamendo | JAMENDO_CLIENT_ID | Catalogue, playback and per-track permitted downloads |
| ytmusic | Node.js 22+ or Deno 2.3+, search.experimental | Song and album playback, compatible music videos |

Archive searches use release metadata and a bounded set of six matching
releases per query. The collection is incomplete. Inspect the item page
and license before reuse. No account or payment is needed for public items.

Get a personal [Jamendo client ID](https://developer.jamendo.com/v3.0/authentication).
The public example ID returned a suspension error during development.
A track needs a positive download flag and a valid HTTPS download URL.
The [API documentation](https://developer.jamendo.com/v3.0/tracks) lists format options.

## YouTube Music and shared links

```sh
music config set search.experimental true
music search "Led Zeppelin Stairway to Heaven" --source ytmusic
music play "Led Zeppelin Stairway to Heaven" --source ytmusic --first --quality best
music tui "Led Zeppelin Stairway to Heaven" --source ytmusic
music album "Led Zeppelin IV" --list-only
music play "https://open.spotify.com/track/5CQ30WqJwcep0pYcV4AMNc" --quality best
music video "https://www.youtube.com/watch?v=iXQUu5Dti4g" --resolution best
```

[ytmusicapi](https://github.com/sigma67/ytmusicapi) searches without account
credentials. Results keep the service ranking. Verify artist and release in
the picker before playing if the exact version matters. [yt-dlp](https://github.com/yt-dlp/yt-dlp)
resolves temporary HTTPS streams at playback time. mpv plays the chosen
stream. Audio variants are lossy with approximate rates. Video requires
a combined audio/video format. The provider does not export recordings.

Public album and playlist links are covered in the [command reference](commands.md#public-spotify-playlists-and-albums).
Public Spotify track links use the page title and artist to find a YouTube
Music recording, preferring the same album. Versions can differ. No Spotify
account, playlist access or Spotify audio is involved. A submitted Spotify link
contacts Spotify and sends the artist and title to YouTube Music. YouTube watch
and youtu.be links select the corresponding recording directly.

This unofficial integration depends on service availability and may break.
Use it where permitted by the [service](https://www.youtube.com/static?template=terms).
Restricted or unavailable tracks may fail. The CLI does not request account cookies.
Use `music config set search.experimental false` to disable this provider.

## Audius

```sh
music config set search.audius true
music providers
music search piano --source audius
music play piano --source audius --quality best
```

The [Audius API](https://docs.audius.co/api/) provides public metadata.
The adapter checks stream access again at playback. Gated, unlisted and
deleted tracks are excluded. The player offers one lossy stream with no
assumed bitrate. Album search and downloads are unavailable for this source.

## Personal libraries

Use a trusted HTTPS server supporting the [Subsonic REST API](https://www.subsonic.org/pages/api.jsp)
and salted token authentication. Set SUBSONIC_URL to the server root including
any path prefix (without /rest), SUBSONIC_USER to your account name and
SUBSONIC_PASSWORD to a dedicated password through your environment or secret manager.
Use a read-only account when available. Keep credentials out of config files
and shell history. Treat server logs as sensitive since request URLs contain
authentication tokens.

```sh
music config set search.subsonic true
music providers --json
music search piano --source subsonic --kind album
music album subsonic:album:123
```

Replace 123 with a returned album ID. The adapter requests original audio
using [raw streaming](https://opensubsonic.github.io/docs/endpoints/stream/).
Reported format and bitrate come from server metadata. Downloads are disabled.
Use a separate MUSIC_HOME for each server because saved track IDs are server-specific.

Enabling either source includes it in searches without an explicit source.
Use `--source local` for local-only searches. Set either option to false to disable it.

## Adding a provider

Implement Provider in a separate module. Define a stable name and advertise
only supported capabilities. Return normalized Track and Album records from
search and get. Keep IDs namespaced and avoid expiring URLs in IDs. Resolve
Media variants just before playback, ordered by provider preference. For
download requests return an empty list unless export is permitted. Register
built-ins in discovery.registry and providers.BUILTINS. Add offline fixtures covering partial responses,
timeouts, missing formats and denied downloads. See tests/test_providers.py.

### Installed plugins

Plugins run as Python code with your account's permissions and environment.
Only install trusted packages in the same environment as music-cli. Declare a
zero-argument factory or Provider subclass in the plugin's pyproject.toml.

```toml
[project.entry-points."music_cli.providers"]
example = "example_provider:ExampleProvider"
```

The entry point must match the provider's name. Use 2–32 lowercase letters,
digits, underscores or hyphens starting with a letter. Built-in names are reserved.
Advertise a nonempty subset of track, album, video, play and download as a frozenset.
Cover lookup by ID, filtered search, media resolution and permission failures
in provider tests before enabling the plugin.

```sh
music config set search.plugins '["example"]'
music providers
music config set search.plugins '[]'
```

Duplicate entry points and failed initialization are skipped with a warning.
The default allowlist is empty.
