# Provider guide

| Name | Requirements | Capabilities |
| --- | --- | --- |
| local | File path or configured directories | Playback, video, albums, export |
| archive | Internet connection | Creative Commons netlabel tracks, album listings, playback and export |
| audius | Enable search.audius | Public song search and streaming |
| subsonic | Enable search.subsonic and set server credentials | Song and album search, original streams |
| jamendo | JAMENDO_CLIENT_ID | Catalogue, playback and per-track permitted downloads |
| ytmusic | Optional catalogue extra and opt-in | Experimental discovery and external links |

Archive searches use release metadata and a bounded set of six matching
releases per query. The collection is incomplete. Inspect the item page
and license before reuse. No account or payment is needed for public items.

Get a personal [Jamendo client ID](https://developer.jamendo.com/v3.0/authentication).
The public example ID returned a suspension error during development.
A track needs a positive download flag and a valid HTTPS download URL.
The [API documentation](https://developer.jamendo.com/v3.0/tracks) lists format options.

Only enable unofficial catalogue access where authorized by the
[service](https://www.youtube.com/static?template=terms). Install with
`uv tool install --reinstall '.[catalogue]'` from a checkout and enable
`music config set search.experimental true`. Provider changes can break this
integration. The app does not extract media from YouTube.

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
