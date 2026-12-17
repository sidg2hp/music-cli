# Provider guide

| Name | Requirements | Capabilities |
| --- | --- | --- |
| local | File path or configured directories | Playback, video, albums, export |
| archive | Internet connection | Creative Commons netlabel tracks, album listings, playback and export |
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

## Adding a provider

Implement Provider in a separate module. Define a stable name and advertise
only supported capabilities. Return normalized Track and Album records from
search and get. Keep IDs namespaced and avoid expiring URLs in IDs. Resolve
Media variants just before playback, ordered by provider preference. For
download requests return an empty list unless export is permitted. Register
in discovery.registry and add offline fixtures covering partial responses,
timeouts, missing formats and denied downloads. See tests/test_providers.py.
