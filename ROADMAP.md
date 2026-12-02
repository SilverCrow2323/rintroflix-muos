# RintrofliX muOS — Project roadmap

## Product boundary
RintrofliX is a controller-first media application for muOS handhelds. It manages user-configured IPTV/M3U sources, local media and explicitly installed add-ons. It does not provide IPTV subscriptions, host media, or guarantee playback for unsupported codecs or provider protocols.

## Current verified baseline
- Python application and muOS launcher are present in the repository.
- Add-ons use a versioned API (v1 actions; v2 source/playback hooks), manifest validation and explicit activation.
- Add-on archive limits and path/symlink checks are implemented in the current branch; host tests cover version constraints and package paths.
- Physical RG35XX H/muOS playback, network-provider behavior and device resource use remain separate hardware gates.

## Release phases
1. **Core integrity:** strict manifest types, archive/path budgets, dependency validation and deterministic host tests.
2. **Media workflows:** verify playlist parsing, local-library indexing, source lifecycle and playback failure reporting.
3. **muOS integration:** validate launcher environment, controller mapping, storage paths, low-memory behavior and clean exit on target hardware.
4. **Distribution:** reproducible application/add-on packaging, checksums, upgrade/rollback notes and user-facing documentation.

## Acceptance criteria
- Invalid manifests and archives fail closed without loading code or following symlinks.
- Version constraints are deterministic and tested at inclusive/exclusive boundaries.
- Add-ons are disabled until explicitly enabled by the user; API v1 cannot claim v2 source/playback capabilities.
- Automated host tests and package checks pass before a release candidate is prepared.
- A stable muOS release additionally requires a physical RG35XX H test covering launch, controller input, local playback, network failure, memory pressure and exit/relaunch.

## Test and release policy
- **Automated:** Python unit/regression tests, compile checks, archive fixtures and shell syntax.
- **Manual host:** inspect logs, settings and add-on failure messages.
- **Hardware:** RG35XX H with the declared muOS version; never infer hardware readiness from host CI.
- **Target:** next 2.6.x maintenance release; stable release remains gated on physical playback and resource validation.


## 2026-12-02 — strict add-on dependency manifest types

- [x] Stop coercing numeric/boolean version constraints into strings; non-string values now fail closed.
- [x] Reject unknown keys in the `requires` object so misspelled dependency declarations cannot be silently ignored.
- [x] Add helper-level and manifest-loading regressions for numeric constraints and misspelled keys.
- [ ] Verify add-on activation and dependency resolution on RG35XX H/muOS; host manifest tests do not prove playback or provider behavior.


## 2026-12-02 — bounded add-on version parsing

- [x] Limit numeric version and dependency-constraint components to ten decimal digits before integer conversion.
- [x] Preserve the existing supported comparison operators and compatible-release boundaries.
- [x] Add regressions for oversized components and the accepted ten-digit boundary.
- [ ] Verify the updated source-sanity workflow; add-on activation and playback on physical muOS remain separate gates.
