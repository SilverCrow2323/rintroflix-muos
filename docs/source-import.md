# Source import status

> [!WARNING]
> This repository is not yet a complete application source mirror. Do not use the current main branch as a release/build source until every required runtime file and the release verification suite have been imported and CI is green.

## Imported modules

| Path | Status | Responsibility |
|---|---|---|
| rintroflix/__init__.py | ✅ Imported | Package version |
| rintroflix/config.py | ✅ Imported | Persistent settings and VoidCast migration |
| rintroflix/net.py | ✅ Imported | Bounded HTTP(S) downloads and cache |
| rintroflix/input.py | ✅ Imported | muOS evdev controller input |
| rintroflix/m3u.py | ✅ Imported | M3U/M3U8 parsing and channel metadata |
| rintroflix/epg.py | ✅ Imported | XMLTV guide parsing and matching |
| rintroflix/addons.py | ✅ Imported | Add-on API v1/v2, validation and lifecycle |
| rintroflix/repository.py | ✅ Imported | HTTPS index and SHA-256 package verification |
| rintroflix/fbdisplay.py | ✅ Imported | Optional framebuffer presentation |
| lib/glyph_install.sh | ✅ Imported | muOS theme glyph installation |
| mux_launch.sh | ⚠️ Imported; review required | muOS launcher and runtime discovery |
| rintroflix/main.py | ⏳ Pending | Main application and screen workflows |
| rintroflix/ui.py | ⏳ Pending | Pygame interface |
| rintroflix/player.py | ⏳ Pending | MPV IPC, playback OSD and controls |
| rintroflix/logos.py | ✅ Imported | Asynchronous channel-logo cache |

## Automated checks

The repository now has two independent workflows:

- [Handbook build and deployment](https://github.com/SilverCrow2323/rintroflix-muos/actions/workflows/docs.yml) — MkDocs strict build and GitHub Pages deployment.
- [Source sanity checks](https://github.com/SilverCrow2323/rintroflix-muos/actions/workflows/source-checks.yml) — Python bytecode compilation, shell syntax validation and required-path checks for the imported subset.

The source sanity workflow passing does **not** mean the application is complete: it can only compile files that are currently present in the repository.

## Package builder integrity — 2026-11-29

The muOS package builder now refuses symlinked source files/directories, special
filesystem entries, duplicate archive paths, output paths inside packaged
source trees and incomplete required runtime entry points. ZIP timestamps and
entry ordering are fixed so identical source trees produce identical package
hashes. The validator checks CRCs, archive-root containment, traversal and
non-regular ZIP entries.

Host regressions live in `tests/test_build_muxapp.py` and are run by the
pull-request source-check workflow. This is packaging-integrity validation,
not a claim that the imported source mirror is feature-complete or ready for
a stable release. The remaining UI/player/source and physical-device gates
above still apply.
 The original project reference documents are also mirrored at the repository root (`ADDON_SDK.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `BUILD-REPORT.md`, `VERSION`).

## Remaining source assets and verification

| Item | Status |
|---|---|
| Cabin font files and font licence | ⏳ Pending |
| App glyph and artwork | ⏳ Pending |
| Add-on SDK, architecture, changelog and build report | ✅ Imported |
| Automated tests (tests/test_core.py) | ⏳ Pending |
| Release builder (tools/build_release.py) | ⏳ Pending |
| 2.6.0 .muxapp and source archive generation in CI | ⏳ Pending |
| Device validation on RG35XX H / H700 | ⏳ Not run in this environment |

## Import rules

- Keep the known personal playlist URL out of source, fixtures, logs and release artifacts.
- Keep TLS certificate verification enabled.
- Treat add-ons as trusted Python code, not sandboxed extensions.
- A repository package digest checks integrity against its index; it does not authenticate the publisher.
- Do not publish a release from a partial source tree.

## Next integration milestone

Import the remaining UI/player modules and assets, then add the complete test suite and release builder. Only after that should CI run Python compilation, unit tests, shell validation, archive CRC/content checks and the private-URL scan before producing a .muxapp.

## Evening integration evidence — 2026-11-28

- Verified [application workflow run #46165215050](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46165215050) on commit `5d530b6`.
- Passed: runtime entry-point checks, Python compilation, shell-script validation, add-on archive security regressions and imported core-module checks.
- This validates the current mirror only. It does not establish parity with the complete 2.6.4 working tree, availability/licensing of missing artwork and fonts, live IPTV/network behavior or playback on muOS hardware.

## Evening hardening — 2026-11-28

- The add-on manager rejects symlinked storage roots during initialization and re-checks them before discovery, activation, removal and archive installation. The complete application compile/source workflow passed with the new regression tests. This does not resolve the incomplete 2.6.4 mirror or qualify live IPTV/playback on muOS hardware.
- Workflow evidence: [#46181658097](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46181658097).
