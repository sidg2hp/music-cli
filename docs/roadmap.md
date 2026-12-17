# Roadmap

The first ten drafts form a stack. Review from the bottom up, starting with
the foundation. Preserve individual commits. Retarget each dependent PR after
its parent merges.

| Phase | Review | Main work |
| --- | --- | --- |
| 0 | [#1](https://github.com/sidg2hp/music-cli/pull/1) | Packaging, tests and CI |
| 1 | [#2](https://github.com/sidg2hp/music-cli/pull/2) | CLI, configuration, diagnostics |
| 2 | [#3](https://github.com/sidg2hp/music-cli/pull/3) | Music providers and discovery |
| 3 | [#4](https://github.com/sidg2hp/music-cli/pull/4) | Quality selection and mpv IPC |
| 4 | [#5](https://github.com/sidg2hp/music-cli/pull/5) | Interactive keyboard player |
| 5 | [#6](https://github.com/sidg2hp/music-cli/pull/6) | Albums, repeat, shuffle and queue |
| 6 | [#7](https://github.com/sidg2hp/music-cli/pull/7) | Authorized downloads and conversion |
| 7 | [#8](https://github.com/sidg2hp/music-cli/pull/8) | Local video and service links |
| 8 | [#9](https://github.com/sidg2hp/music-cli/pull/9) | History, resume, favorites and privacy |
| 9 | [#10](https://github.com/sidg2hp/music-cli/pull/10) | Account-free provider, integration tests and packaging |

## Before a public release

- Confirm the software license and review provider requirements.
- Verify WSLg, interactive Git Bash and native audio/video on real desktops.
- Exercise Jamendo using a personal active client ID.
- Review CI, build checksums and release notes. Publishing is a separate step.

## After evaluating the MVP

10. Background service, media keys, notifications and sleep timer.
11. Playlists, discovery, lyrics and optional statistics.
12. Optional full-screen mode, artwork, visualizer and gapless playback.
13. Provider compatibility suite, Audius, personal servers and plugins.
